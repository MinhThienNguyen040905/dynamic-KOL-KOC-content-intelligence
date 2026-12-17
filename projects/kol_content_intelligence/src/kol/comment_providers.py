"""Comment-only Groq and Ollama adapters."""

import json
import os
from dataclasses import dataclass

import httpx

from kol.comment_model import (
    PROMPT_VERSION,
    SYSTEM,
    BatchDecision,
    CommentAPIError,
    env_values,
    validate_decision,
)
from kol.multimodal import digest


@dataclass(frozen=True, repr=False)
class Fallback:
    name: str
    model: str
    cap: int | None
    key: str = ""

    @property
    def fingerprint(self):
        return digest(
            [
                self.name,
                self.model,
                PROMPT_VERSION,
                SYSTEM,
                BatchDecision.model_json_schema(),
                "keyed-local-v2" if self.name == "local" else "chat-json-v1",
            ]
        )


def fallbacks():
    values = env_values(os.getenv("COMMENT_API_ENV_FILE", ".env.comments"))
    key = os.getenv("GROQ_API_KEY", values.get("GROQ_API_KEY", "")).strip()
    cap = int(values.get("COMMENT_GROQ_DAILY_CAP", "10"))
    providers = []
    if key and cap > 0:
        providers.append(
            Fallback("groq", values.get("COMMENT_GROQ_MODEL", "llama-3.3-70b-versatile"), cap, key)
        )
    providers.append(Fallback("local", os.getenv("OLLAMA_MODEL", "llama3.2:3b"), None))
    return providers


def analyze_chat(config, request, transport=None):
    items = [{k: i[k] for k in ("ref", "text", "parent_text") if k in i} for i in request["items"]]
    messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": json.dumps(
                {"post_context": request["context"], "comments": items}, ensure_ascii=False
            ),
        },
    ]
    args = {"model": config.model, "messages": messages, "stream": False}
    headers = {}
    if config.name == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers["Authorization"] = "Bearer " + config.key
        args.update(
            response_format={"type": "json_object"}, temperature=0, max_completion_tokens=4096
        )
    else:
        url = "http://ollama-v2:11434/api/chat"
        # Small models can repeat or omit refs in an array. Require one named field per input.
        definitions = BatchDecision.model_json_schema()["$defs"]
        decision = definitions["CommentDecision"]
        del decision["properties"]["ref"]
        decision["required"].remove("ref")
        opinions = decision["properties"]["opinions"]
        definitions["CommentDecision"] = {
            "oneOf": [
                {
                    "type": "object",
                    "properties": {
                        "status": {"const": "analyzed"},
                        "opinions": {**opinions, "minItems": 1},
                    },
                    "required": ["status", "opinions"],
                    "additionalProperties": False,
                },
                {
                    "type": "object",
                    "properties": {
                        "status": {"enum": ["needs_review", "insufficient_information"]},
                        "opinions": {"const": []},
                    },
                    "required": ["status", "opinions"],
                    "additionalProperties": False,
                },
            ]
        }
        refs = [item["ref"] for item in items]
        schema = {
            "type": "object",
            "$defs": definitions,
            "additionalProperties": False,
            "properties": {ref: {"$ref": "#/$defs/CommentDecision"} for ref in refs},
            "required": refs,
        }
        messages[0]["content"] += (
            "\nUse the provided JSON schema. Key each decision by its supplied ref."
        )
        args.update(
            format=schema,
            options={"temperature": 0, "num_ctx": 8192, "num_predict": 2048},
        )
    try:
        with httpx.Client(transport=transport, timeout=150, follow_redirects=False) as client:
            response = client.post(url, json=args, headers=headers)
            if response.status_code != 200:
                raise CommentAPIError(
                    "provider_http_error", response.status_code, response.headers.get("retry-after")
                )
            body = response.json()
        if config.name == "groq":
            choice = body["choices"][0]
            complete = choice["finish_reason"] == "stop"
            content = choice["message"]["content"]
            usage = {
                k: v
                for k, v in body.get("usage", {}).items()
                if k in ("prompt_tokens", "completion_tokens") and isinstance(v, int)
            }
        else:
            complete = (
                body.get("done")
                and body.get("done_reason") == "stop"
                and body.get("model") == config.model
            )
            content = body["message"]["content"]
            usage = {k: body[k] for k in ("prompt_eval_count", "eval_count") if k in body}
        if not complete:
            raise CommentAPIError("provider_incomplete_response")
        parsed = json.loads(content)
        if config.name == "local":
            if not isinstance(parsed, dict) or set(parsed) != set(refs):
                raise CommentAPIError("response_comment_mismatch")
            parsed = {"comments": [dict(parsed[ref], ref=ref) for ref in refs]}
        result = validate_decision(parsed, items)
        return dict(
            result,
            provider=config.name,
            requested_model=config.model,
            reported_model=str(body.get("model", ""))[:200],
            prompt_version=PROMPT_VERSION,
            provider_fingerprint=config.fingerprint,
            usage=usage,
            label_origin="llm_proposal",
            review_status="pending",
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        raise CommentAPIError("provider_transport_or_schema_error") from None
