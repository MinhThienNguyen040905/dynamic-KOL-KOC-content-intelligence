import copy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from kol.ai import app
from kol.collector_adapters import youtube_preparation
from kol.multimodal import AnalysisValidationRequest, PreparationRequest, prepare
from kol.replay import read_events
from kol.taxonomy import Taxonomy, load_taxonomy

ROOT = Path(__file__).parents[1]
SHA = "a" * 64


@pytest.fixture
def request_data():
    return {
        "content": {
            "source": "facebook",
            "source_id": "post-1",
            "creator_id": "creator-1",
            "source_revision": "v1",
            "content_type": "post",
            "data_origin": "synthetic",
            "published_at": "2026-11-29T00:00:00Z",
            "text": "Hướng dẫn tẩy trang",
            "media": [
                {
                    "media_id": "photo",
                    "kind": "image",
                    "position": 0,
                    "storage_uri": "s3://test/photo.jpg",
                    "sha256": SHA,
                    "status": "ready",
                },
                {"media_id": "clip", "kind": "video", "position": 1},
                {
                    "media_id": "cover",
                    "kind": "image",
                    "role": "thumbnail",
                    "parent_media_id": "clip",
                    "position": 2,
                },
            ],
        },
        "extractions": [
            {
                "media_id": "photo",
                "kind": "ocr",
                "status": "ready",
                "text": "Tẩy trang",
                "provider": "fixture",
                "model_version": "ocr-test-v1",
                "input_sha256": SHA,
            },
            {
                "media_id": "clip",
                "kind": "transcript",
                "status": "ready",
                "text": "Rửa mặt",
                "provider": "fixture",
                "model_version": "stt-test-v1",
                "input_sha256": "b" * 64,
            },
        ],
    }


def result_for(request):
    prepared = prepare(PreparationRequest.model_validate(request))
    return {
        "content_key": prepared.content_key,
        "input_version": prepared.input_version,
        "model_version": "test-fixture",
        "taxonomy_id": "kol-content-topics",
        "taxonomy_version": "draft-0.2",
        "status": "classified",
        "topic_paths": [
            [
                "beauty",
                "beauty.skincare",
                "beauty.skincare.cleansing",
                "beauty.skincare.cleansing.makeup_removal",
            ]
        ],
        "used_modalities": ["text", "image", "transcript", "ocr"],
    }


@pytest.mark.parametrize("source", ["youtube", "tiktok", "facebook", "instagram"])
def test_platform_and_mixed_attachments_form_one_model_input(request_data, source):
    request_data["content"]["source"] = source
    prepared = prepare(PreparationRequest.model_validate(request_data))
    assert prepared.available_modalities == ["image", "ocr", "text", "transcript"]
    assert len(prepared.images) == 1  # Pending cover is not represented as a usable image.
    assert [block.field for block in prepared.text_blocks] == ["text", "ocr", "transcript"]
    assert len(prepared.content_key) == 64
    assert all(block.media_id != "cover" for block in prepared.text_blocks)


def test_input_version_stable_on_retry_but_changes_when_artifact_changes(request_data):
    first = prepare(PreparationRequest.model_validate(request_data))
    request_data["content"]["observed_at"] = "2026-12-01T00:00:00Z"
    request_data["content"]["creator_id"] = "other-account-metadata"
    request_data["extractions"].reverse()
    retry = prepare(PreparationRequest.model_validate(request_data))
    assert first.input_version == retry.input_version
    request_data["extractions"][0]["model_version"] = "stt-test-v2"
    changed = prepare(PreparationRequest.model_validate(request_data))
    assert changed.content_key == first.content_key
    assert changed.input_version != first.input_version


def test_same_native_id_on_different_platforms_is_not_same_content(request_data):
    first = prepare(PreparationRequest.model_validate(request_data))
    request_data["content"]["source"] = "instagram"
    assert prepare(PreparationRequest.model_validate(request_data)).content_key != first.content_key


def test_missing_modalities_are_explicit_and_do_not_invent_text(request_data):
    request_data["extractions"] = []
    for media in request_data["content"]["media"]:
        media.update(status="unavailable", reason="access_denied")
    prepared = prepare(PreparationRequest.model_validate(request_data))
    assert prepared.available_modalities == ["text"]
    assert prepared.images == []
    assert all(block.field == "text" for block in prepared.text_blocks)
    assert any(
        state.modality == "transcript" and state.status == "pending"
        for state in prepared.modality_states
    )


def test_text_only_image_only_and_no_usable_features(request_data):
    text_only = copy.deepcopy(request_data)
    text_only["content"]["media"] = []
    text_only["extractions"] = []
    assert prepare(PreparationRequest.model_validate(text_only)).available_modalities == ["text"]
    image_only = copy.deepcopy(request_data)
    image_only["content"]["text"] = ""
    image_only["content"]["media"] = image_only["content"]["media"][:1]
    image_only["extractions"] = []
    assert prepare(PreparationRequest.model_validate(image_only)).available_modalities == ["image"]
    image_only["content"]["media"][0].update(status="pending")
    assert prepare(PreparationRequest.model_validate(image_only)).available_modalities == []


@pytest.mark.parametrize(
    "problem",
    [
        "orphan_cover",
        "duplicate_id",
        "wrong_kind",
        "checksum",
        "missing_provenance",
        "duplicate_extraction",
        "naive_time",
    ],
)
def test_invalid_media_or_provenance_rejected(request_data, problem):
    if problem == "orphan_cover":
        request_data["content"]["media"][-1]["parent_media_id"] = "unknown"
    elif problem == "duplicate_id":
        request_data["content"]["media"][-1]["media_id"] = "photo"
    elif problem == "wrong_kind":
        request_data["extractions"][0]["kind"] = "transcript"
    elif problem == "checksum":
        request_data["extractions"][0]["input_sha256"] = "f" * 64
    elif problem == "missing_provenance":
        request_data["extractions"][0].pop("model_version")
    elif problem == "duplicate_extraction":
        request_data["extractions"].append(copy.deepcopy(request_data["extractions"][0]))
    else:
        request_data["content"]["published_at"] = "2026-11-29T00:00:00"
    with pytest.raises(ValidationError):
        PreparationRequest.model_validate(request_data)


def test_valid_topic_paths_deduplicate_shared_ancestor_counts(request_data):
    result = result_for(request_data)
    result["topic_paths"].append(["beauty", "beauty.haircare", "beauty.haircare.styling"])
    validated = AnalysisValidationRequest(request=request_data, analysis=result)
    nodes = load_taxonomy().validate_paths(validated.analysis.topic_paths)
    assert len(nodes) == 6
    assert "beauty" in nodes


@pytest.mark.parametrize(
    "problem",
    [
        "wrong_parent",
        "root",
        "duplicate",
        "redundant_parent",
        "unknown_version",
        "stale_input",
        "unused_modality",
        "abstain_with_paths",
    ],
)
def test_analysis_rejects_invalid_paths_or_stale_input(request_data, problem):
    result = result_for(request_data)
    if problem == "wrong_parent":
        result["topic_paths"] = [["technology", "beauty.skincare"]]
    elif problem == "root":
        result["topic_paths"][0].insert(0, "content")
    elif problem == "duplicate":
        result["topic_paths"] *= 2
    elif problem == "redundant_parent":
        result["topic_paths"].append(["beauty"])
    elif problem == "unknown_version":
        result["taxonomy_version"] = "unapproved-v999"
    elif problem == "stale_input":
        result["input_version"] = "0" * 64
    elif problem == "unused_modality":
        request_data["extractions"] = []
        updated = prepare(PreparationRequest.model_validate(request_data))
        result["input_version"] = updated.input_version
    else:
        result["status"] = "needs_review"
    with pytest.raises(ValidationError):
        AnalysisValidationRequest(request=request_data, analysis=result)


def test_taxonomy_integrity_and_packaged_copy_match():
    resource = (
        ROOT / "projects/kol_content_intelligence/src/kol/taxonomies/kol-topics-draft-v0.2.json"
    )
    assert (
        resource.read_bytes() == (ROOT / "data/taxonomies/kol-topics-draft-v0.2.json").read_bytes()
    )
    taxonomy = load_taxonomy()
    assert len(taxonomy.nodes) == 280
    bad = copy.deepcopy(taxonomy.document)
    bad["nodes"][1]["parent_id"] = "missing-parent"
    with pytest.raises(ValueError):
        Taxonomy(bad)


def test_v2_http_prepares_and_validates_without_inference_or_database(request_data):
    client = TestClient(app)
    response = client.post("/v2/prepare", json=request_data)
    assert response.status_code == 200
    assert response.json()["available_modalities"] == ["image", "ocr", "text", "transcript"]
    result = client.post(
        "/v2/validate-analysis",
        json={
            "request": request_data,
            "analysis": result_for(request_data),
        },
    )
    assert result.status_code == 200 and result.json()["persisted"] is False
    assert result.json()["taxonomy_status"] == "draft"
    assert "topic_inference" in client.get("/v2/capabilities").json()["not_implemented"]
    assert client.get("/v2/taxonomy").json()["version"] == "draft-0.2"
    assert client.post("/v2/prepare", json={}).status_code == 422


def test_youtube_adapter_records_thumbnail_without_downloading():
    event = read_events(ROOT / "data/samples/demo.jsonl", "test-v2").__next__()
    values = event.model_dump(exclude={"event_id"})
    values["source"] = "youtube"
    from kol.models import Event

    event = Event.create(**values)
    request = youtube_preparation(
        event,
        {
            "thumbnails": {
                "default": {"url": "https://example.invalid/small.jpg"},
                "high": {"url": "https://example.invalid/large.jpg"},
            }
        },
    )
    assert request.content.media[1].source_uri.endswith("large.jpg")
    assert request.content.media[1].status == "pending"
    assert prepare(request).images == []


def test_synthetic_v2_samples_and_legacy_replay_guard():
    path = ROOT / "data/samples/multimodal-v2.jsonl"
    requests = [
        PreparationRequest.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(requests) == 6
    assert all(request.content.data_origin == "synthetic" for request in requests)
    assert len({prepare(request).content_key for request in requests}) == 6
    with pytest.raises(ValueError, match="V2 input"):
        list(read_events(path, "guard"))
