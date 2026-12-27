"""Optional text classifier adapter. No weights, training, or network downloads on startup."""

import os
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import Field

from kol.multimodal import AnalysisValidationRequest, Contract, TopicAnalysis, digest, prepare
from kol.taxonomy import load_taxonomy
from kol.topic_evidence import path_for


@dataclass(frozen=True)
class TrainedSettings:
    url: str = ""
    timeout: float = 120
    max_text_bytes: int = 131072
    default_backend: str = "ollama"

    @classmethod
    def from_env(cls):
        return cls(
            url=os.getenv("TRAINED_CLASSIFIER_URL", "").strip(),
            timeout=float(os.getenv("TRAINED_CLASSIFIER_TIMEOUT_SECONDS", "120")),
            max_text_bytes=int(os.getenv("TRAINED_CLASSIFIER_MAX_TEXT_BYTES", "131072")),
            default_backend=os.getenv("V2_DEFAULT_CLASSIFIER", "ollama"),
        )


class TrainedPrediction(Contract):
    """The trained server must bind a prediction to both its input and frozen tree."""

    content_key: str
    input_version: str
    taxonomy_id: str
    taxonomy_version: str
    taxonomy_checksum: str
    model: str = Field(min_length=1, max_length=200)
    model_version: str = Field(min_length=1, max_length=300)
    model_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: Literal["classified", "needs_review", "insufficient_information", "out_of_taxonomy"]
    terminal_nodes: list[str] = Field(default_factory=list, max_length=16)
    used_modalities: list[Literal["text", "transcript", "ocr"]] = Field(
        default_factory=list, max_length=3
    )


def classifier_options(settings):
    return {
        "default": "trained"
        if settings.url and settings.default_backend == "trained"
        else "ollama",
        "classifiers": [
            {"id": "ollama", "label": "Model hiện tại (chữ + ảnh)", "configured": True},
            {
                "id": "trained",
                "label": "Model đã train (văn bản)",
                "configured": bool(settings.url),
                "status": "configured_not_probed" if settings.url else "not_configured",
                "supported_modalities": ["text", "transcript", "ocr"],
                "note": "Chỉ dùng chữ; không phân tích trực tiếp hình ảnh. Cần checkpoint đã train.",
            },
        ],
    }


def infer_trained(request, settings, transport=None):
    # Imported lazily to avoid a circular import with the served AI router.
    from kol.ollama_service import InferenceResponse

    try:
        parsed = urlsplit(settings.url)
    except ValueError as exc:
        raise HTTPException(503, "trained_classifier_invalid_url") from exc
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(503, "trained_classifier_not_configured")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise HTTPException(503, "trained_classifier_invalid_url")
    prepared = prepare(request)
    if sum(len(b.text.encode("utf-8")) for b in prepared.text_blocks) > settings.max_text_bytes:
        raise HTTPException(413, "trained_classifier_text_budget_exceeded")
    if not prepared.text_blocks:
        raise HTTPException(409, "trained_classifier_requires_text")
    tree = load_taxonomy()
    taxonomy_checksum = digest(tree.document)
    payload = {
        "schema_version": "1",
        "content_key": prepared.content_key,
        "input_version": prepared.input_version,
        "taxonomy_id": tree.taxonomy_id,
        "taxonomy_version": tree.version,
        "taxonomy_checksum": taxonomy_checksum,
        "text_blocks": [block.model_dump(mode="json") for block in prepared.text_blocks],
    }
    try:
        with httpx.Client(
            timeout=httpx.Timeout(settings.timeout, connect=5),
            transport=transport,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            response = client.post(settings.url, json=payload)
            response.raise_for_status()
            prediction = TrainedPrediction.model_validate(response.json())
        for name in ("content_key", "input_version", "taxonomy_id", "taxonomy_version"):
            if getattr(prediction, name) != payload[name]:
                raise ValueError("Trained prediction identity mismatch")
        if prediction.taxonomy_checksum != taxonomy_checksum:
            raise ValueError("Trained classifier does not support this exact taxonomy")
        if len(set(prediction.terminal_nodes)) != len(prediction.terminal_nodes):
            raise ValueError("Duplicate trained labels")
        if any(node == tree.root or node not in tree.nodes for node in prediction.terminal_nodes):
            raise ValueError("Unknown trained label")
        paths = [path_for(tree, node) for node in prediction.terminal_nodes]
        # Canonicalize a parent predicted together with a more specific descendant.
        paths = [p for p in paths if not any(p != q and q[: len(p)] == p for q in paths)]
        analysis = TopicAnalysis(
            content_key=prepared.content_key,
            input_version=prepared.input_version,
            taxonomy_id=tree.taxonomy_id,
            taxonomy_version=tree.version,
            model_version="trained/"
            + digest(
                {
                    "model": prediction.model,
                    "version": prediction.model_version,
                    "weights": prediction.model_digest,
                    "taxonomy": taxonomy_checksum,
                    "policy": "trained-text-adapter-v1",
                }
            ),
            status=prediction.status,
            topic_paths=paths,
            used_modalities=prediction.used_modalities,
        )
        AnalysisValidationRequest(request=request, analysis=analysis)
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "trained_classifier_timeout") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(503, "trained_classifier_unavailable") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(502, "trained_classifier_invalid_prediction") from exc
    return InferenceResponse(
        analysis=analysis,
        backend="trained",
        model=prediction.model,
        model_digest=prediction.model_digest,
        prompt_version="trained-text-adapter-v1",
        input_policy="text-only-v1",
        omitted_modalities=sorted(
            set(prepared.available_modalities) - set(analysis.used_modalities)
        ),
        taxonomy_status=tree.document["status"],
        processing_details={
            "policy": "trained-text-adapter-v1",
            "artifact_version": prediction.model_version,
            "taxonomy_checksum": taxonomy_checksum,
            "source_manifest": [
                {"field": b.field, "media_id": b.media_id} for b in prepared.text_blocks
            ],
            "evidence_policy": "classifier_prediction_without_generated_quotes",
        },
    )
