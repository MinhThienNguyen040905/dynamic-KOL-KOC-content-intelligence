import copy
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from test_v2_pipeline import backend_handler

from kol import automation, v2_store
from kol.media_pipeline import Pipeline
from kol.multimodal import PreparationRequest, digest, prepare
from kol.ollama_service import OllamaSettings, create_app
from kol.taxonomy_evolution import EvolutionSettings
from kol.trained_classifier import TrainedSettings
from kol.v2_events import ContentEnvelope, ProcessingPolicy


@pytest.fixture
def post():
    return {
        "content": {
            "source": "synthetic",
            "source_id": "trained-test",
            "creator_id": "PRIVATE-CREATOR",
            "source_revision": "r1",
            "data_origin": "synthetic",
            "published_at": "2026-12-19T00:00:00Z",
            "content_type": "post",
            "text": "Hướng dẫn chăm sóc da.",
        }
    }


def app_client(handler=None, **kwargs):
    return TestClient(
        create_app(
            OllamaSettings(),
            httpx.MockTransport(backend_handler),
            evolution_settings=EvolutionSettings(enabled=False),
            trained_settings=TrainedSettings(url="http://trained/predict" if handler else ""),
            trained_transport=httpx.MockTransport(handler) if handler else None,
            **kwargs,
        )
    )


def prediction(request, **changes):
    body = json.loads(request.content)
    return {
        **{
            key: body[key]
            for key in (
                "content_key",
                "input_version",
                "taxonomy_id",
                "taxonomy_version",
                "taxonomy_checksum",
            )
        },
        "model": "phobert-test-fixture",
        "model_version": "test-checkpoint-v1",
        "model_digest": "c" * 64,
        "status": "classified",
        "terminal_nodes": ["beauty.skincare"],
        "used_modalities": ["text"],
        **changes,
    }


def test_default_stays_ollama_and_unconfigured_option_is_explicit(post):
    client = app_client()
    registry = client.get("/v2/classifiers").json()
    assert registry["default"] == "ollama"
    assert registry["classifiers"][1]["configured"] is False
    response = client.post("/v2/analyze-content", json=post)
    assert response.status_code == 200, response.text
    assert response.json()["backend"] == "ollama"
    assert "classifier_selection" not in response.json()["processing_details"]
    assert (
        client.post("/v2/analyze-content?classifier_backend=unknown", json=post).status_code == 422
    )


def test_selected_trained_model_is_used_with_identity_and_without_person_metadata(post):
    captured = []

    def handler(request):
        captured.append(json.loads(request.content))
        return httpx.Response(200, json=prediction(request))

    response = app_client(handler).post(
        "/v2/analyze-content?classifier_backend=trained&trained_fallback=false", json=post
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["backend"] == "trained"
    assert result["analysis"]["model_version"].startswith("trained/")
    assert (
        result["analysis"]["input_version"]
        == prepare(PreparationRequest.model_validate(post)).input_version
    )
    assert result["analysis"]["topic_paths"] == [["beauty", "beauty.skincare"]]
    assert result["processing_details"]["classifier_selection"] == {
        "requested": "trained",
        "used": "trained",
        "fallback": False,
        "reason": None,
    }
    assert "PRIVATE-CREATOR" not in json.dumps(captured)
    assert "images" not in captured[0]
    assert len(captured) == 1
    assert result["evolution"] is None


@pytest.mark.parametrize("strict", [True, False])
def test_missing_trained_model_falls_back_only_when_allowed(post, strict):
    response = app_client().post(
        "/v2/analyze-content",
        params={"classifier_backend": "trained", "trained_fallback": not strict},
        json=post,
    )
    if strict:
        assert response.status_code == 503
        assert response.json()["detail"] == "trained_classifier_not_configured"
    else:
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["backend"] == "ollama"
        selection = result["processing_details"]["classifier_selection"]
        assert selection["fallback"] is True
        assert selection["reason"] == "trained_classifier_not_configured"
        assert result["analysis"]["model_version"].startswith("ollama/")


@pytest.mark.parametrize(
    "change",
    [
        {"content_key": "d" * 64},
        {"input_version": "d" * 64},
        {"taxonomy_version": "new-untrained-version"},
        {"taxonomy_checksum": "d" * 64},
        {"terminal_nodes": ["unknown-node"]},
        {"terminal_nodes": ["beauty", "beauty"]},
        {"terminal_nodes": []},
        {"used_modalities": ["image"]},
        {"used_modalities": ["ocr"]},
        {"used_modalities": []},
        {"model_digest": "unversioned"},
    ],
)
def test_bad_or_stale_trained_prediction_is_never_committed_as_a_label(post, change):
    def handler(request):
        return httpx.Response(200, json=prediction(request, **change))

    client = app_client(handler)
    strict = client.post(
        "/v2/analyze-content?classifier_backend=trained&trained_fallback=false", json=post
    )
    assert strict.status_code == 502, strict.text
    fallback = client.post("/v2/analyze-content?classifier_backend=trained", json=post)
    assert fallback.status_code == 200, fallback.text
    assert fallback.json()["backend"] == "ollama"
    assert fallback.json()["processing_details"]["classifier_selection"]["fallback"] is True


def test_needs_review_is_a_valid_trained_result_not_a_fallback_trigger(post):
    def handler(request):
        return httpx.Response(
            200,
            json=prediction(
                request, status="needs_review", terminal_nodes=[], used_modalities=["text"]
            ),
        )

    result = (
        app_client(handler).post("/v2/analyze-content?classifier_backend=trained", json=post).json()
    )
    assert result["backend"] == "trained"
    assert result["analysis"]["status"] == "needs_review"
    assert result["processing_details"]["classifier_selection"]["fallback"] is False


@pytest.mark.parametrize(
    "failure,status,reason",
    [
        ("timeout", 504, "trained_classifier_timeout"),
        ("http", 503, "trained_classifier_unavailable"),
    ],
)
def test_trained_operational_failure_is_redacted_and_can_fallback(post, failure, status, reason):
    def handler(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("PRIVATE provider detail", request=request)
        return httpx.Response(500, text="PRIVATE provider detail")

    client = app_client(handler)
    response = client.post(
        "/v2/analyze-content?classifier_backend=trained&trained_fallback=false", json=post
    )
    assert response.status_code == status
    assert response.json()["detail"] == reason
    fallback = client.post("/v2/analyze-content?classifier_backend=trained", json=post)
    assert fallback.status_code == 200
    assert "PRIVATE" not in fallback.text


def test_images_are_explicitly_omitted_in_trained_text_mode(post):
    post["content"]["media"] = [
        {
            "media_id": "image",
            "kind": "image",
            "status": "ready",
            "sha256": "a" * 64,
            "storage_uri": "file:///not-read-by-trained-adapter.jpg",
        }
    ]

    def handler(request):
        assert "storage_uri" not in request.content.decode()
        return httpx.Response(200, json=prediction(request))

    result = (
        app_client(handler)
        .post("/v2/analyze-content?classifier_backend=trained&trained_fallback=false", json=post)
        .json()
    )
    assert result["input_policy"] == "text-only-v1"
    assert result["analysis"]["used_modalities"] == ["text"]
    assert result["omitted_modalities"] == ["image"]
    post["content"]["text"] = ""
    response = app_client(handler).post(
        "/v2/analyze-content?classifier_backend=trained&trained_fallback=false", json=post
    )
    assert response.status_code == 409


def test_ocr_and_transcript_are_sent_as_separate_source_blocks(post):
    post["content"]["media"] = [
        {"media_id": "photo", "kind": "image", "status": "unavailable", "reason": "test"},
        {
            "media_id": "video",
            "kind": "video",
            "position": 1,
            "status": "unavailable",
            "reason": "test",
        },
    ]
    post["extractions"] = [
        {
            "media_id": "photo",
            "kind": "ocr",
            "status": "ready",
            "text": "Chăm sóc da",
            "provider": "test",
            "model_version": "ocr-test",
            "input_sha256": "a" * 64,
        },
        {
            "media_id": "video",
            "kind": "transcript",
            "status": "ready",
            "text": "Dưỡng da",
            "provider": "test",
            "model_version": "stt-test",
            "input_sha256": "b" * 64,
        },
    ]

    def handler(request):
        blocks = json.loads(request.content)["text_blocks"]
        assert [b["field"] for b in blocks] == ["text", "ocr", "transcript"]
        return httpx.Response(
            200, json=prediction(request, used_modalities=["text", "ocr", "transcript"])
        )

    response = app_client(handler).post(
        "/v2/analyze-content?classifier_backend=trained&trained_fallback=false", json=post
    )
    assert response.status_code == 200, response.text


def test_media_pipeline_preserves_selection_through_inference_and_result(post):
    def handler(request):
        return httpx.Response(200, json=prediction(request))

    body = Pipeline(client=app_client(handler)).run(
        post,
        ProcessingPolicy(
            stt=False, ocr=False, classifier_backend="trained", trained_fallback=False
        ),
    )
    assert body["result"]["backend"] == "trained"
    assert body["result"]["processing_details"]["classifier_selection"]["used"] == "trained"
    assert body["taxonomy"]["version"] == "draft-0.2"


def test_default_job_identity_remains_backward_compatible_and_selections_are_distinct(post):
    request = PreparationRequest.model_validate(post)
    old_policy = {
        "stt": True,
        "ocr": True,
        "strict_media": False,
        "taxonomy_version": None,
        "model_release": "active",
        "reprocess_key": "",
    }
    original = digest(
        {
            "run_id": "r",
            "content_key": request.content.content_key,
            "input_version": prepare(request).input_version,
            "policy": old_policy,
        }
    )
    assert ContentEnvelope(run_id="r", request=request).job_id == original
    trained = ContentEnvelope(
        run_id="r", request=request, policy=ProcessingPolicy(classifier_backend="trained")
    )
    strict = trained.model_copy(
        update={"policy": trained.policy.model_copy(update={"trained_fallback": False})}
    )
    assert len({original, trained.job_id, strict.job_id}) == 3


def test_automatic_ollama_reprocessing_does_not_override_trained_selection(post, monkeypatch):
    rows = [
        {
            "state": "completed",
            "served_release": "old",
            "request": post,
            "processing_policy": ProcessingPolicy(classifier_backend=choice).model_dump(),
        }
        for choice in ["ollama", "trained"]
    ]
    monkeypatch.setattr(v2_store, "content_rows", lambda run: copy.deepcopy(rows))
    sent = []
    monkeypatch.setattr(v2_store, "submit", lambda event: sent.append(event))
    v2_store.reprocess("r", ProcessingPolicy(model_release="new"), automatic=True)
    assert len(sent) == 1
    assert sent[0].policy.classifier_backend == "ollama"


def test_watch_policy_supports_backend_and_rejects_unknown_values():
    body = automation.WatchRequest(
        url="https://www.tiktok.com/@fixture", classifier_backend="trained", trained_fallback=False
    )
    assert body.classifier_backend == "trained" and body.trained_fallback is False
    with pytest.raises(ValueError):
        automation.WatchRequest(url=body.url, classifier_backend="invalid")


@pytest.mark.parametrize("url", ["http://[", "file:///model", "http://user:secret@model/predict"])
def test_invalid_trained_endpoint_is_not_contacted(post, url):
    from fastapi import HTTPException

    from kol.trained_classifier import infer_trained

    def forbidden(request):
        raise AssertionError("Invalid endpoint must not receive a request")

    with pytest.raises(HTTPException) as caught:
        infer_trained(
            PreparationRequest.model_validate(post),
            TrainedSettings(url=url),
            httpx.MockTransport(forbidden),
        )
    assert caught.value.status_code == 503
    assert "secret" not in str(caught.value.detail)


def test_trained_text_budget_rejects_whole_input_without_truncating(post):
    from fastapi import HTTPException

    from kol.trained_classifier import infer_trained

    with pytest.raises(HTTPException) as caught:
        infer_trained(
            PreparationRequest.model_validate(post),
            TrainedSettings(url="http://trained/predict", max_text_bytes=1),
        )
    assert caught.value.status_code == 413


def test_watch_classifier_endpoint_keeps_selection_separate_from_enabled(monkeypatch):
    from kol.automation_api import ClassifierSelection, set_classifier

    captured = []
    monkeypatch.setattr(
        automation,
        "set_classifier",
        lambda key, policy: captured.append((key, policy)) or {"watch_id": key, "policy": policy},
    )
    result = set_classifier(
        "watch", ClassifierSelection(classifier_backend="trained", trained_fallback=False)
    )
    assert result["policy"] == {"classifier_backend": "trained", "trained_fallback": False}
    assert captured[0][0] == "watch"
    with pytest.raises(ValueError):
        ClassifierSelection(classifier_backend="trained", enabled=True)


def test_application_proxies_classifier_configuration_without_mutating_jobs(monkeypatch):
    from kol import v2_api

    original = httpx.Client

    def handler(request):
        assert request.method == "GET" and request.url.path == "/v2/classifiers"
        return httpx.Response(
            200, json={"default": "ollama", "classifiers": [{"id": "trained", "configured": False}]}
        )

    monkeypatch.setattr(
        v2_api.httpx,
        "Client",
        lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs),
    )
    result = v2_api.classifiers()
    assert result["default"] == "ollama"
    assert result["classifiers"][0]["configured"] is False
