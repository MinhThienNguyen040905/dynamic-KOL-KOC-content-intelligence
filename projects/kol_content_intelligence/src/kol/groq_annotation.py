"""Groq vision topic labeling with bounded, source-checked route/refine calls."""

import base64
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from kol.annotation_provider import ProviderError
from kol.media_io import image_bytes
from kol.multimodal import AnalysisValidationRequest, TopicAnalysis, digest, prepare
from kol.ollama_service import SYSTEM_PROMPT, ModelDecision
from kol.topic_evidence import MAX_ROOTS, POLICY, path_for, sources_for, supported_decision

PROMPT = "groq-dataset-route-refine-v1"


class GroqError(ProviderError):
    def __init__(self, code, *, quota=False, retry_after=None, limit_info=None):
        super().__init__(code, quota=quota)
        self.retry_after = retry_after
        self.limit_info = limit_info or {}


@dataclass(frozen=True, repr=False)
class GroqSettings:
    credential: str = ""
    model: str = "qwen/qwen3.8-27b"

    @classmethod
    def load(cls, path):
        values = {}
        names = {"GROQ_API_KEY", "ANNOTATION_GROQ_MODEL"}
        if path and Path(path).is_file():
            for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.strip().partition("=")
                if sep and key.strip() in names:
                    values[key.strip()] = value.strip().strip("\"'")
        values.update({name: os.environ[name] for name in names if name in os.environ})
        config = cls(values.get("GROQ_API_KEY", ""), values.get("ANNOTATION_GROQ_MODEL", cls.model))
        # This adapter's image and reasoning policy is specific to the verified model.
        if config.model != cls.model:
            raise ValueError(
                "Unsupported annotation Groq model; validate a new adapter policy first"
            )
        return config

    @property
    def public(self):
        return {
            "model": self.model,
            "endpoint": "https://api.groq.com/openai/v1/chat/completions",
            "prompt": PROMPT,
            "system": SYSTEM_PROMPT,
            "guard": POLICY,
            "schema": ModelDecision.model_json_schema(),
            "max_completion_tokens": 1536,
            "reasoning_effort": "none",
            "max_images": 3,
            "temperature": 0,
        }


class GroqAnnotator:
    def __init__(self, settings, media_root, transport=None):
        self.settings, self.media_root, self.transport = settings, media_root, transport
        self.remaining_tokens = None
        self.reset_at = 0

    def infer(self, request, tree, reserve):
        prepared = prepare(request)
        if (
            len(prepared.images) > 3
            or sum(len(b.text.encode("utf-8")) for b in prepared.text_blocks) > 8192
        ):
            raise GroqError("groq_input_limit_no_truncation")
        sources = sources_for(prepared, True)
        images = [
            base64.b64encode(image_bytes(i.storage_uri, i.sha256, self.media_root)).decode("ascii")
            for i in prepared.images
        ]
        roots = [n for n, node in tree.nodes.items() if node["parent_id"] == tree.root]
        stage, allowed = "route", roots
        stages, evidence, all_issues, used = [], [], [], []
        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        reported_model = None
        paths, status = [], "insufficient_information"
        for _ in range(2):
            schema = ModelDecision.model_json_schema()
            schema["properties"]["terminal_nodes"]["items"]["enum"] = allowed
            payload = {
                "stage": stage,
                "taxonomy": [
                    [
                        n,
                        tree.nodes[n]["name"],
                        tree.nodes[n]["parent_id"],
                        tree.nodes[n].get("definition", ""),
                    ]
                    for n in allowed
                ],
                "sources": sources,
                "available_modalities": prepared.available_modalities,
            }
            content = [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]
            for index, data in enumerate(images):
                content.extend(
                    [
                        {"type": "text", "text": f"Image source_id=i{index}"},
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/jpeg;base64," + data},
                        },
                    ]
                )
            body = {
                "model": self.settings.model,
                "temperature": 0,
                "max_completion_tokens": 1536,
                "reasoning_effort": "none",
                "response_format": {"type": "json_object"},
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT
                        + "\nReturn JSON matching this schema:\n"
                        + json.dumps(schema),
                    },
                    {"role": "user", "content": content},
                ],
            }
            # Callback commits a unique stage reservation BEFORE each HTTP attempt.
            # Pace new calls using provider headers; this never retries a sent request.
            estimated_tokens = (
                len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
                + len(body["messages"][0]["content"].encode("utf-8"))
            ) // 3
            estimated_tokens += 2048 * len(images) + 1536
            wait = self.reset_at - time.monotonic()
            if (
                self.remaining_tokens is not None
                and self.remaining_tokens < estimated_tokens
                and 0 < wait <= 65
            ):
                time.sleep(wait)
            reserve(stage)
            answer = self.message(body)
            if answer.get("model") != self.settings.model:
                raise GroqError("groq_model_mismatch")
            reported_model = answer["model"]
            try:
                choice = answer["choices"][0]
                if choice["finish_reason"] != "stop":
                    raise GroqError("groq_incomplete_output")
                decision = ModelDecision.model_validate_json(choice["message"]["content"])
                paths, checked, issues, modalities = supported_decision(
                    decision, tree, allowed, sources, prepared.available_modalities
                )
                if stage == "route" and len(paths) > MAX_ROOTS:
                    issues.append("too_many_broad_topics")
                for name in usage:
                    value = answer.get("usage", {}).get(name, 0)
                    if type(value) is int:
                        usage[name] += value
                stages.append(
                    {
                        "stage": stage,
                        "status": decision.status,
                        "raw_terminal_nodes": decision.terminal_nodes,
                        "evidence": [e.model_dump() for e in decision.evidence],
                        "verified_evidence": checked,
                        "issues": issues,
                    }
                )
                evidence.extend(checked)
                all_issues.extend(issues)
                used = sorted(set(used) | set(modalities))
                status = "needs_review" if issues else decision.status
                if issues or decision.status != "classified":
                    paths = []
                    break
                if stage == "refine":
                    break
                chosen = {p[0] for p in paths}
                allowed = [
                    n for n in tree.nodes if n != tree.root and path_for(tree, n)[0] in chosen
                ]
                stage = "refine"
            except (ValueError, KeyError, TypeError, IndexError):
                raise GroqError("groq_invalid_result") from None
        analysis = TopicAnalysis(
            content_key=prepared.content_key,
            input_version=prepared.input_version,
            taxonomy_id=tree.taxonomy_id,
            taxonomy_version=tree.version,
            model_version="annotation/groq/" + digest(self.settings.public),
            status=status,
            topic_paths=paths,
            used_modalities=used,
        )
        AnalysisValidationRequest(request=request, analysis=analysis)
        return {
            "analysis": analysis.model_dump(mode="json"),
            "backend": "groq",
            "model": self.settings.model,
            "reported_model": reported_model,
            "usage": usage,
            "processing_details": {
                "policy": POLICY,
                "stages": stages,
                "evidence": evidence,
                "guard_issues": sorted(set(all_issues)),
            },
        }

    def message(self, body):
        try:
            with httpx.Client(
                timeout=120, follow_redirects=False, trust_env=False, transport=self.transport
            ) as client:
                with client.stream(
                    "POST",
                    self.settings.public["endpoint"],
                    json=body,
                    headers={"Authorization": "Bearer " + self.settings.credential},
                ) as r:
                    if not r.is_success:
                        try:
                            retry = float(r.headers["retry-after"])
                            if not 0 <= retry <= 86400 * 31:
                                retry = None
                        except (KeyError, ValueError):
                            retry = None
                        # Keep only fixed categories and numeric limits, never error text,
                        # which may echo private inputs or provider credentials.
                        error_raw = bytearray()
                        for part in r.iter_bytes():
                            error_raw.extend(part)
                            if len(error_raw) > 65536:
                                error_raw.clear()
                                break
                        try:
                            message = json.loads(error_raw).get("error", {}).get("message", "")
                            message = message if isinstance(message, str) else ""
                        except (ValueError, AttributeError):
                            message = ""
                        info = {"request_too_large": "request too large" in message.lower()}
                        for field in ("Limit", "Requested", "Used"):
                            match = re.search(field + r"[: ]+(\d+)", message)
                            if match:
                                info[field.lower()] = int(match[1])
                        raise GroqError(
                            f"groq_http_{r.status_code}",
                            quota=r.status_code in (402, 429),
                            retry_after=retry,
                            limit_info=info,
                        )
                    raw = bytearray()
                    for block in r.iter_bytes():
                        raw.extend(block)
                        if len(raw) > 4_000_000:
                            raise GroqError("groq_response_too_large")
                    try:
                        self.remaining_tokens = int(r.headers["x-ratelimit-remaining-tokens"])
                        reset = r.headers["x-ratelimit-reset-tokens"]
                        parts = re.fullmatch(r"(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", reset)
                        seconds = (60 * int(parts[1] or 0) + float(parts[2] or 0)) if parts else 0
                        self.reset_at = time.monotonic() + seconds
                    except (KeyError, ValueError):
                        self.remaining_tokens = None
            answer = json.loads(raw)
            if not isinstance(answer, dict):
                raise GroqError("groq_invalid_result")
            return answer
        except httpx.HTTPError:
            raise GroqError("groq_connection_failed_no_retry") from None
        except (ValueError, TypeError):
            raise GroqError("groq_invalid_result") from None
