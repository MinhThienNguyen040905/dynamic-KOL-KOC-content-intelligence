"""Bounded Messages topic proposals using the same source evidence guard as V2."""

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from kol.media_io import image_bytes
from kol.multimodal import AnalysisValidationRequest, TopicAnalysis, digest, prepare
from kol.ollama_service import SYSTEM_PROMPT, ModelDecision
from kol.topic_evidence import POLICY, sources_for, supported_decision

PROMPT = "dataset-topic-proposal-v1"


class ProviderError(Exception):
    def __init__(self, code, *, quota=False):
        super().__init__(code)
        self.code, self.quota = code, quota


def checked_annotation(request, tree, decision, *, backend, public, model, reported_model, usage):
    prepared = prepare(request)
    paths, evidence, issues, used = supported_decision(
        decision,
        tree,
        set(tree.nodes) - {tree.root},
        sources_for(prepared, True),
        prepared.available_modalities,
    )
    analysis = TopicAnalysis(
        content_key=prepared.content_key,
        input_version=prepared.input_version,
        taxonomy_id=tree.taxonomy_id,
        taxonomy_version=tree.version,
        model_version=f"annotation/{backend}/"
        + digest({**public, "reported_model": reported_model}),
        status="needs_review" if issues else decision.status,
        topic_paths=[] if issues else paths,
        used_modalities=used,
    )
    AnalysisValidationRequest(request=request, analysis=analysis)
    return {
        "analysis": analysis.model_dump(mode="json"),
        "model": model,
        "reported_model": reported_model,
        "backend": backend,
        "processing_details": {"evidence": evidence, "guard_issues": issues},
        "usage": usage,
    }


@dataclass(frozen=True, repr=False)
class ClaudeSettings:
    base_url: str = "https://1gw.gwai.cloud"
    model: str = "claude-sonnet-4-6"
    credential: str = ""
    auth_mode: str = "x-api-key"
    api_version: str = "2023-06-01"
    user_agent: str = "curl/8.7.1"

    @classmethod
    def load(cls, path):
        names = {
            "ANTHROPIC_BASE_URL",
            "ANNOTATION_MODEL",
            "ANTHROPIC_AUTH_TOKEN",
            "ANTHROPIC_API_KEY",
            "ANTHROPIC_AUTH_MODE",
            "ANTHROPIC_API_VERSION",
            "ANTHROPIC_USER_AGENT",
        }
        values = {}
        if path and Path(path).is_file():
            for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.strip().partition("=")
                if sep and key.strip() in names:
                    values[key.strip()] = value.strip().strip("\"'")
        values.update({key: os.environ[key] for key in names if key in os.environ})
        mode = values.get("ANTHROPIC_AUTH_MODE", cls.auth_mode)
        token, key = values.get("ANTHROPIC_AUTH_TOKEN", ""), values.get("ANTHROPIC_API_KEY", "")
        if mode == "auto":
            mode = "bearer" if token else "x-api-key"
        config = cls(
            base_url=values.get("ANTHROPIC_BASE_URL", cls.base_url).rstrip("/"),
            model=values.get("ANNOTATION_MODEL", cls.model),
            credential=(token or key) if mode == "bearer" else (key or token),
            auth_mode=mode,
            api_version=values.get("ANTHROPIC_API_VERSION", cls.api_version),
            user_agent=values.get("ANTHROPIC_USER_AGENT", cls.user_agent),
        )
        parsed = urlsplit(config.base_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path.rstrip("/") not in ("", "/v1")
            or config.auth_mode not in ("bearer", "x-api-key")
            or not config.model.strip()
        ):
            raise ValueError("Invalid annotation provider configuration")
        return config

    @property
    def public(self):
        return {
            "endpoint": self.base_url,
            "model": self.model,
            "auth_mode": self.auth_mode,
            "api_version": self.api_version,
            "user_agent": self.user_agent,
            "prompt": PROMPT,
            "system": SYSTEM_PROMPT,
            "guard": POLICY,
            "schema": ModelDecision.model_json_schema(),
            "max_tokens": 2048,
        }


class ClaudeAnnotator:
    def __init__(self, settings, media_root, transport=None):
        self.settings, self.media_root, self.transport = settings, media_root, transport

    def payload(self, request, tree):
        prepared = prepare(request)
        if (
            len(prepared.images) > 8
            or sum(len(b.text.encode("utf-8")) for b in prepared.text_blocks) > 131072
        ):
            raise ProviderError("annotation_input_limit_no_truncation")
        sources = sources_for(prepared, True)
        content = [
            {
                "type": "text",
                "text": json.dumps(
                    {
                        "sources": sources,
                        "available_modalities": prepared.available_modalities,
                    },
                    ensure_ascii=False,
                ),
            }
        ]
        for index, image in enumerate(prepared.images):
            raw = image_bytes(image.storage_uri, image.sha256, self.media_root)
            content.extend(
                [
                    {"type": "text", "text": f"Image source_id=i{index}"},
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": base64.b64encode(raw).decode("ascii"),
                        },
                    },
                ]
            )
        body = {
            "model": self.settings.model,
            "max_tokens": 2048,
            "temperature": 0,
            "system": SYSTEM_PROMPT
            + "\nReturn one JSON object matching this schema:\n"
            + json.dumps(ModelDecision.model_json_schema())
            + "\nTaxonomy:\n"
            + json.dumps(tree.document, ensure_ascii=False),
            "messages": [{"role": "user", "content": content}],
        }
        return body

    def infer(self, request, tree, body):
        config = self.settings
        headers = {"anthropic-version": config.api_version, "User-Agent": config.user_agent}
        headers.update(
            {"Authorization": "Bearer " + config.credential}
            if config.auth_mode == "bearer"
            else {"x-api-key": config.credential}
        )
        endpoint = config.base_url + (
            "/messages" if config.base_url.endswith("/v1") else "/v1/messages"
        )
        try:
            with httpx.Client(
                timeout=120, follow_redirects=False, trust_env=False, transport=self.transport
            ) as client:
                with client.stream("POST", endpoint, headers=headers, json=body) as response:
                    if not response.is_success:
                        code = response.status_code
                        raise ProviderError(f"api_http_{code}", quota=code in (402, 429))
                    raw = bytearray()
                    for block in response.iter_bytes():
                        raw.extend(block)
                        if len(raw) > 4_000_000:
                            raise ProviderError("api_response_too_large")
            answer = json.loads(raw)
            if answer.get("stop_reason") not in ("end_turn", "stop_sequence"):
                raise ProviderError("api_incomplete_output")
            text = "".join(b["text"] for b in answer["content"] if b["type"] == "text")
            text = text.strip()
            if text.startswith("```json\n") and text.endswith("```"):
                text = text[8:-3].strip()
            decision = ModelDecision.model_validate_json(text)
            return checked_annotation(
                request,
                tree,
                decision,
                backend="claude",
                public=config.public,
                model=config.model,
                reported_model=answer.get("model"),
                usage={
                    key: value
                    for key, value in answer.get("usage", {}).items()
                    if key in ("input_tokens", "output_tokens") and type(value) is int
                },
            )
        except httpx.HTTPError:
            raise ProviderError("api_connection_failed_no_retry") from None
        except (ValueError, KeyError, TypeError):
            raise ProviderError("api_invalid_result") from None
