"""Beeknoee chat/vision topic labels; never call invoice/document extraction APIs."""

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from kol.annotation_provider import ClaudeAnnotator, ProviderError, checked_annotation
from kol.ollama_service import SYSTEM_PROMPT, ModelDecision
from kol.topic_evidence import POLICY


class BeeknoeeError(ProviderError):
    def __init__(self, code, *, quota=False, retry_after=None):
        super().__init__(code, quota=quota)
        self.retry_after = retry_after


@dataclass(frozen=True, repr=False)
class BeeknoeeSettings:
    credential: str = ""
    base_url: str = "https://platform.beeknoee.com/v1"
    model: str = "bee-tok/deepseek-v4.1-flash-1214"
    max_requests: int = 1785

    @classmethod
    def load(cls, path):
        names = {"BEEKNOEE_API_KEY", "BEEKNOEE_BASE_URL", "BEEKNOEE_MODEL", "BEEKNOEE_MAX_REQUESTS"}
        values = {}
        if path and Path(path).is_file():
            for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
                name, sep, value = line.strip().partition("=")
                if sep and name.strip() in names:
                    values[name.strip()] = value.strip().strip("\"'")
        values.update({n: os.environ[n] for n in names if n in os.environ})
        config = cls(
            values.get("BEEKNOEE_API_KEY", ""),
            values.get("BEEKNOEE_BASE_URL", cls.base_url).rstrip("/"),
            values.get("BEEKNOEE_MODEL", cls.model),
            int(values.get("BEEKNOEE_MAX_REQUESTS", cls.max_requests)),
        )
        url = urlsplit(config.base_url)
        if (
            url.scheme != "https"
            or url.hostname != "platform.beeknoee.com"
            or url.port not in (None, 443)
            or url.path not in ("/v1", "/api/v1")
            or url.username
            or url.password
            or url.query
            or url.fragment
            or not re.fullmatch(r"[a-zA-Z0-9_./:-]{1,160}", config.model)
            or config.max_requests < 0
        ):
            raise ValueError("Invalid Beeknoee endpoint, model or budget")
        if config.credential and any(not 33 <= ord(c) <= 126 for c in config.credential):
            raise ValueError("Beeknoee credential contains invalid characters")
        return config

    @property
    def public(self):
        return {
            "endpoint": self.base_url + "/chat/completions",
            "model": self.model,
            "prompt": "beeknoee-topic-proposals-v1",
            "system": SYSTEM_PROMPT,
            "schema": ModelDecision.model_json_schema(),
            "guard": POLICY,
            "max_tokens": 2048,
            "stream": True,
            "input_policy": "text-image-v1",
            "parser": "complete-sse-or-json-v1",
        }


class BeeknoeeAnnotator(ClaudeAnnotator):
    def payload(self, request, tree):
        source = super().payload(request, tree)
        content = []
        for part in source["messages"][0]["content"]:
            if part["type"] == "text":
                content.append(part)
            else:
                image = part["source"]
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{image['media_type']};base64,{image['data']}"},
                    }
                )
        return {
            "model": self.settings.model,
            "max_tokens": 2048,
            "stream": True,
            "messages": [
                {"role": "system", "content": source["system"]},
                {"role": "user", "content": content},
            ],
        }

    def infer(self, request, tree, body):
        try:
            answer = self.message(body)
            reported = answer.get("model", "")
            if (
                not isinstance(reported, str)
                or reported.rsplit("/", 1)[-1] != self.settings.model.rsplit("/", 1)[-1]
            ):
                raise BeeknoeeError("beeknoee_model_mismatch")
            choice = answer["choices"][0]
            if choice["finish_reason"] != "stop":
                raise BeeknoeeError("beeknoee_incomplete_output")
            text = choice["message"]["content"].strip()
            if text.startswith("```json\n") and text.endswith("```"):
                text = text[8:-3].strip()
            decision = ModelDecision.model_validate_json(text)
            usage = {
                k: v
                for k, v in answer.get("usage", {}).items()
                if k in ("prompt_tokens", "completion_tokens", "total_tokens") and type(v) is int
            }
            return checked_annotation(
                request,
                tree,
                decision,
                backend="beeknoee",
                public=self.settings.public,
                model=self.settings.model,
                reported_model=reported,
                usage=usage,
            )
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            raise BeeknoeeError("beeknoee_invalid_result") from None

    def message(self, body):
        try:
            with httpx.Client(
                timeout=httpx.Timeout(120, connect=15),
                follow_redirects=False,
                trust_env=False,
                transport=self.transport,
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
                            retry = retry if 0 <= retry <= 86400 * 31 else None
                        except (ValueError, KeyError):
                            retry = None
                        raise BeeknoeeError(
                            f"beeknoee_http_{r.status_code}",
                            quota=r.status_code in (402, 429),
                            retry_after=retry,
                        )
                    if "text/event-stream" not in r.headers.get("content-type", ""):
                        raw = bytearray()
                        for part in r.iter_bytes():
                            raw.extend(part)
                            if len(raw) > 4_000_000:
                                raise BeeknoeeError("beeknoee_response_too_large")
                        return json.loads(raw)
                    pieces, reported, finish, usage = [], None, None, {}
                    size, done, started = 0, False, time.monotonic()
                    for line in r.iter_lines():
                        size += len(line.encode("utf-8"))
                        if size > 4_000_000 or time.monotonic() - started > 240:
                            raise BeeknoeeError("beeknoee_stream_limit")
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            done = True
                            break
                        event = json.loads(data)
                        if event.get("model"):
                            if reported is not None and reported != event["model"]:
                                raise BeeknoeeError("beeknoee_model_changed")
                            reported = event["model"]
                        if isinstance(event.get("usage"), dict):
                            usage = event["usage"]
                        for choice in event.get("choices", []):
                            if choice.get("index", 0) != 0:
                                raise BeeknoeeError("beeknoee_unexpected_choice")
                            text = choice.get("delta", {}).get("content")
                            if text is not None:
                                if not isinstance(text, str):
                                    raise BeeknoeeError("beeknoee_invalid_result")
                                pieces.append(text)
                            if choice.get("finish_reason") is not None:
                                finish = choice["finish_reason"]
                    if not done or finish is None:
                        raise BeeknoeeError("beeknoee_incomplete_output")
                    return {
                        "model": reported,
                        "usage": usage,
                        "choices": [
                            {"finish_reason": finish, "message": {"content": "".join(pieces)}}
                        ],
                    }
        except httpx.HTTPError:
            raise BeeknoeeError("beeknoee_connection_failed_no_retry") from None
        except (ValueError, TypeError, KeyError, AttributeError):
            raise BeeknoeeError("beeknoee_invalid_result") from None
