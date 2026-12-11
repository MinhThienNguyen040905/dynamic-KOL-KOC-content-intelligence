"""Inspectable V2 preparation/validation endpoints, separate from legacy inference."""

from fastapi import APIRouter

from kol.multimodal import (
    AnalysisValidationRequest,
    PreparationRequest,
    PreparedInput,
    prepare,
)
from kol.taxonomy import load_taxonomy

router = APIRouter(prefix="/v2", tags=["multimodal contracts"])


@router.get("/capabilities")
def capabilities():
    return {
        "schema_version": "2",
        "sources": ["youtube", "tiktok", "facebook", "instagram", "synthetic"],
        "unit": "one source post or standalone video, including all its attachments",
        "implemented": [
            "schema_validation",
            "input_preparation",
            "topic_path_validation",
        ],
        "not_implemented": [
            "media_download",
            "speech_to_text",
            "ocr",
            "image_encoding",
            "topic_inference",
            "v2_streaming",
            "v2_database_sink",
            "v2_profile_dashboard",
            "tiktok_collector",
            "facebook_collector",
            "instagram_collector",
        ],
        "taxonomy_status": load_taxonomy().document["status"],
    }


@router.get("/taxonomy")
def taxonomy(version: str | None = None):
    from fastapi import HTTPException

    try:
        return load_taxonomy(version).document
    except ValueError as exc:
        raise HTTPException(404, "Unknown taxonomy version") from exc


@router.post("/prepare", response_model=PreparedInput)
def prepare_input(request: PreparationRequest):
    return prepare(request)


@router.post("/validate-analysis")
def validate_analysis(body: AnalysisValidationRequest):
    tree = load_taxonomy(body.analysis.taxonomy_version)
    nodes = tree.validate_paths(body.analysis.topic_paths)
    return {
        "valid": True,
        "persisted": False,
        "taxonomy_status": tree.document["status"],
        "content_key": body.analysis.content_key,
        "input_version": body.analysis.input_version,
        "contributing_nodes": sorted(nodes),
    }
