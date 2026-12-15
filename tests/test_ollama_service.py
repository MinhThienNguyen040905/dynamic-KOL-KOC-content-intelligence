import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import httpx
import pytest
from fastapi.testclient import TestClient

from kol.inference_client import analyze
from kol.multimodal import PreparationRequest, prepare
from kol.ollama_service import OllamaSettings, create_app


@pytest.fixture
def request_data():
    return {
        "content": {
            "source": "synthetic",
            "source_id": "served-ai-test",
            "source_revision": "v1",
            "creator_id": "DO-NOT-SEND-CREATOR",
            "content_type": "post",
            "data_origin": "synthetic",
            "published_at": "2026-12-10T00:00:00Z",
            "text": "Hướng dẫn tẩy trang",
            "url": "https://DO-NOT-SEND-URL.invalid",
        }
    }


def backend_handler(decision=None, error=None, captured=None, digest_change=False, routing=None):
    decision = decision or {
        "status": "classified",
        "terminal_nodes": ["beauty.skincare.cleansing.makeup_removal"],
        "used_modalities": ["text"],
    }
    calls = 0

    def handler(request):
        nonlocal calls
        if error:
            return error(request)
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.21"})
        if request.url.path == "/api/tags":
            calls += 1
            return httpx.Response(
                200,
                json={
                    "models": [
                        {"name": "llama3.2:3b", "digest": str(calls) if digest_change else "a" * 64}
                    ]
                },
            )
        assert request.url.path == "/api/chat"
        body = json.loads(request.content)
        if captured is not None:
            captured.append(body)
        payload = json.loads(body["messages"][1]["content"])
        output = dict(decision)
        if payload.get("stage") == "route":
            output["terminal_nodes"] = list(
                dict.fromkeys(n.split(".")[0] for n in decision["terminal_nodes"])
            )
        if "evidence" not in output or payload.get("stage") == "route":
            output["evidence"] = [
                {
                    "node": node,
                    "source_id": payload["sources"][0]["source_id"],
                    "quote": payload["sources"][0].get("text", "A visible subject"),
                }
                for node in output["terminal_nodes"]
            ]
        if payload.get("stage") == "route" and routing is not None:
            output = routing
        return httpx.Response(
            200,
            json={
                "model": "llama3.2:3b",
                "done": True,
                "done_reason": "stop",
                "message": {"content": json.dumps(output)},
            },
        )

    return handler


def client_for(handler, **settings):
    return TestClient(create_app(OllamaSettings(**settings), httpx.MockTransport(handler)))


def test_http_client_to_service_to_ollama_validates_input_and_provenance(request_data):
    captured = []
    client = client_for(backend_handler(captured=captured))
    request = PreparationRequest.model_validate(request_data)
    result = analyze(client, request)
    assert result.analysis.input_version == prepare(request).input_version
    assert result.analysis.topic_paths[0] == [
        "beauty",
        "beauty.skincare",
        "beauty.skincare.cleansing",
        "beauty.skincare.cleansing.makeup_removal",
    ]
    assert "a" * 64 in result.analysis.model_version
    assert result.persisted is False and result.taxonomy_status == "draft"
    assert captured[0]["stream"] is False
    assert captured[0]["truncate"] is False and captured[0]["shift"] is False
    assert captured[0]["format"]["additionalProperties"] is False
    assert captured[0]["options"]["temperature"] == 0
    prompt = json.dumps(captured)
    assert "DO-NOT-SEND-CREATOR" not in prompt and "DO-NOT-SEND-URL" not in prompt
    assert client.get("/ready").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/v2/taxonomy").json()["version"] == "draft-0.2"
    assert "topic_inference" in client.get("/v2/capabilities").json()["implemented"]
    assert client.post("/analyze", json=request_data).status_code == 404
    assert client.post("/v2/analyze", json={}).status_code == 422


@pytest.mark.parametrize(
    "change",
    [
        {"terminal_nodes": ["unknown"]},
        {"terminal_nodes": ["content"]},
        {"terminal_nodes": []},
        {"used_modalities": ["transcript"]},
        {"used_modalities": ["image"]},
        {"used_modalities": []},
        {"status": "out_of_taxonomy"},
    ],
)
def test_invalid_model_result_is_operational_error_not_a_label(request_data, change):
    decision = {"status": "classified", "terminal_nodes": ["beauty"], "used_modalities": ["text"]}
    decision.update(change)
    client = client_for(backend_handler(decision))
    assert client.post("/v2/analyze", json=request_data).status_code == 502


def test_generated_duplicate_ancestor_paths_are_canonicalized_and_raw_nodes_preserved(request_data):
    request_data["content"]["text"] = "Chăm sóc da và dưỡng tóc là hai phần độc lập."
    nodes = ["beauty", "beauty.skincare", "beauty.skincare", "beauty.haircare"]
    response = client_for(
        backend_handler(
            {
                "status": "classified",
                "terminal_nodes": nodes,
                "used_modalities": ["text"],
                "evidence": [
                    {"node": "beauty.skincare", "source_id": "t0", "quote": "Chăm sóc da"},
                    {"node": "beauty.haircare", "source_id": "t0", "quote": "dưỡng tóc"},
                ],
            }
        )
    ).post("/v2/analyze", json=request_data)
    assert response.status_code == 200
    body = response.json()
    assert body["analysis"]["topic_paths"] == [
        ["beauty", "beauty.haircare"],
        ["beauty", "beauty.skincare"],
    ]
    assert body["processing_details"]["raw_terminal_nodes"] == nodes
    assert body["processing_details"]["policy"] == "hierarchical-source-evidence-v2"


def test_empty_features_abstain_without_calling_ollama(request_data):
    request_data["content"].update(
        text="",
        media=[{"media_id": "pending-photo", "kind": "image"}],
    )

    def unexpected(request):
        pytest.fail("No Ollama call expected")

    result = client_for(unexpected).post("/v2/analyze", json=request_data).json()
    assert result["analysis"]["status"] == "insufficient_information"
    assert result["analysis"]["used_modalities"] == []
    assert result["model_digest"] is None


def test_ready_image_is_explicitly_omitted_without_opening_uri(request_data):
    request_data["content"]["media"] = [
        {
            "media_id": "photo",
            "kind": "image",
            "status": "ready",
            "sha256": "b" * 64,
            "storage_uri": "file:///private/must-not-read.jpg",
        }
    ]
    client = client_for(backend_handler())
    result = client.post("/v2/analyze", json=request_data).json()
    assert result["omitted_modalities"] == ["image"]
    assert result["analysis"]["used_modalities"] == ["text"]
    request_data["content"]["text"] = ""
    result = client.post("/v2/analyze", json=request_data).json()
    assert result["omitted_modalities"] == ["image"]
    assert result["analysis"]["status"] == "insufficient_information"


def test_input_budget_rejects_without_silent_truncation(request_data):
    def unexpected(request):
        pytest.fail("Oversized input must be rejected before a backend call")

    assert (
        client_for(unexpected, max_text_bytes=1).post("/v2/analyze", json=request_data).status_code
        == 413
    )


@pytest.mark.parametrize(
    "problem,status",
    [
        ("offline", 503),
        ("timeout", 504),
        ("missing", 503),
        ("http", 502),
        ("json", 502),
    ],
)
def test_backend_failures_are_bounded_and_do_not_become_topic_results(
    request_data, problem, status
):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if problem == "offline":
            raise httpx.ConnectError("offline", request=request)
        if problem == "timeout":
            raise httpx.ReadTimeout("timeout", request=request)
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.21"})
        if problem == "missing":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "llama3.2:3b", "digest": "a" * 64}]}
            )
        if problem == "http":
            return httpx.Response(500, text="backend internal error")
        if problem == "json":
            return httpx.Response(
                200,
                json={
                    "model": "llama3.2:3b",
                    "done": True,
                    "done_reason": "stop",
                    "message": {"content": "invalid"},
                },
            )
        return httpx.Response(200, json={"done": True, "done_reason": "length"})

    response = client_for(handler).post("/v2/analyze", json=request_data)
    assert response.status_code == status
    assert "analysis" not in response.json()
    assert len(calls) <= 3  # No unbounded or implicit retries.


def test_model_tag_changes_are_rejected(request_data):
    client = client_for(backend_handler(digest_change=True))
    assert client.post("/v2/analyze", json=request_data).status_code == 502


def test_client_rejects_stale_analysis(request_data):
    client = client_for(backend_handler())
    result = client.post("/v2/analyze", json=request_data).json()
    result["analysis"]["input_version"] = "0" * 64
    with httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=result)),
        base_url="http://test/",
    ) as remote:
        with pytest.raises(ValueError, match="does not match"):
            analyze(remote, PreparationRequest.model_validate(request_data))


def test_concurrent_request_is_rejected_and_slot_is_released(request_data):
    started, release = Event(), Event()
    original = backend_handler()

    def handler(request):
        if request.url.path == "/api/chat":
            started.set()
            assert release.wait(timeout=10)
        return original(request)

    client = client_for(handler)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, "/v2/analyze", json=request_data)
        try:
            assert started.wait(timeout=10)
            busy = client.post("/v2/analyze", json=request_data)
            assert busy.status_code == 429 and busy.headers["retry-after"] == "5"
        finally:
            release.set()
        assert first.result(timeout=10).status_code == 200
    assert client.post("/v2/analyze", json=request_data).status_code == 200


def test_chat_from_wrong_model_is_rejected(request_data):
    original = backend_handler()

    def handler(request):
        response = original(request)
        if request.url.path == "/api/chat":
            body = response.json()
            body["model"] = "different-model:latest"
            return httpx.Response(200, json=body)
        return response

    assert client_for(handler).post("/v2/analyze", json=request_data).status_code == 502


def test_backend_context_overflow_is_rejected_without_truncation(request_data):
    original = backend_handler()

    def handler(request):
        if request.url.path == "/api/chat":
            return httpx.Response(400, json={"error": "input length exceeds context length"})
        return original(request)

    assert (
        client_for(handler, num_ctx=4096).post("/v2/analyze", json=request_data).status_code == 413
    )


def test_unsupported_ollama_version_fails_readiness_and_inference(request_data):
    def handler(request):
        assert request.url.path == "/api/version"
        return httpx.Response(200, json={"version": "0.1.0"})

    client = client_for(handler)
    assert client.get("/ready").status_code == 503
    assert client.post("/v2/analyze", json=request_data).status_code == 503


@pytest.mark.parametrize(
    "evidence,reason",
    [
        ([], "topic_without_evidence"),
        (
            [{"node": "technology.ai.assistants", "source_id": "t0", "quote": "Tẩy trang mỗi tối"}],
            "evidence_quote_not_in_source",
        ),
        (
            [{"node": "technology.ai.assistants", "source_id": "not-a-source", "quote": "Siri AI"}],
            "evidence_source_unavailable",
        ),
    ],
)
def test_ungrounded_specific_labels_become_review_not_profile_labels(
    request_data, evidence, reason
):
    request_data["content"]["text"] = "Hướng dẫn sử dụng Siri AI mới trong iOS."
    decision = {
        "status": "classified",
        "terminal_nodes": ["technology.ai.assistants"],
        "used_modalities": ["text"],
        "evidence": evidence,
    }
    result = client_for(backend_handler(decision)).post("/v2/analyze", json=request_data)
    assert result.status_code == 200
    body = result.json()
    assert body["analysis"]["status"] == "needs_review" and body["analysis"]["topic_paths"] == []
    assert reason in body["processing_details"]["guard_issues"]


def test_generic_reused_quote_cannot_generate_sibling_topic_sweep(request_data):
    request_data["content"]["text"] = "Hướng dẫn sử dụng Siri AI."
    labels = ["technology.ai.assistants", "technology.ai.automation"]
    decision = {
        "status": "classified",
        "terminal_nodes": labels,
        "used_modalities": ["text"],
        "evidence": [{"node": node, "source_id": "t0", "quote": "Siri AI"} for node in labels],
    }
    body = client_for(backend_handler(decision)).post("/v2/analyze", json=request_data).json()
    assert body["analysis"]["status"] == "needs_review" and not body["analysis"]["topic_paths"]
    assert "shared_evidence_for_independent_topics" in body["processing_details"]["guard_issues"]


def test_parent_label_is_valid_and_refinement_only_sees_routed_subtree(request_data):
    captured = []
    request_data["content"]["text"] = "Tìm hiểu ứng dụng trí tuệ nhân tạo."
    decision = {
        "status": "classified",
        "terminal_nodes": ["technology.ai"],
        "used_modalities": ["text"],
        "evidence": [{"node": "technology.ai", "source_id": "t0", "quote": "trí tuệ nhân tạo"}],
    }
    body = (
        client_for(backend_handler(decision, captured=captured))
        .post("/v2/analyze", json=request_data)
        .json()
    )
    assert body["analysis"]["topic_paths"] == [["technology", "technology.ai"]]
    assert len(captured) == 2
    first = json.loads(captured[0]["messages"][1]["content"])
    second = json.loads(captured[1]["messages"][1]["content"])
    assert first["stage"] == "route" and len(first["taxonomy"]) == 16
    assert second["stage"] == "refine" and all(
        node[0].startswith("technology") for node in second["taxonomy"]
    )
    assert len(second["taxonomy"]) < len(first["taxonomy"]) * 3


def test_independent_topics_need_different_source_evidence(request_data):
    request_data["content"]["text"] = "Hướng dẫn tẩy trang. Sau đó đánh giá laptop."
    route = {
        "status": "classified",
        "terminal_nodes": ["beauty", "technology"],
        "used_modalities": ["text"],
        "evidence": [
            {"node": "beauty", "source_id": "t0", "quote": "tẩy trang"},
            {"node": "technology", "source_id": "t0", "quote": "đánh giá laptop"},
        ],
    }
    final = {
        "status": "classified",
        "terminal_nodes": [
            "beauty.skincare.cleansing.makeup_removal",
            "technology.devices.computers.laptops",
        ],
        "used_modalities": ["text"],
        "evidence": [
            {
                "node": "beauty.skincare.cleansing.makeup_removal",
                "source_id": "t0",
                "quote": "tẩy trang",
            },
            {
                "node": "technology.devices.computers.laptops",
                "source_id": "t0",
                "quote": "đánh giá laptop",
            },
        ],
    }
    body = (
        client_for(backend_handler(final, routing=route))
        .post("/v2/analyze", json=request_data)
        .json()
    )
    assert body["analysis"]["status"] == "classified" and len(body["analysis"]["topic_paths"]) == 2


def test_a_proposal_cannot_escape_routed_branch(request_data):
    route = {
        "status": "classified",
        "terminal_nodes": ["beauty"],
        "used_modalities": ["text"],
        "evidence": [{"node": "beauty", "source_id": "t0", "quote": "tẩy trang"}],
    }
    final = {
        "status": "classified",
        "terminal_nodes": ["technology"],
        "used_modalities": ["text"],
        "evidence": [],
    }
    assert (
        client_for(backend_handler(final, routing=route))
        .post("/v2/analyze", json=request_data)
        .status_code
        == 502
    )


def test_unicode_normalization_of_real_quote_does_not_change_input_identity(request_data):
    import unicodedata

    request_data["content"]["text"] = unicodedata.normalize("NFD", "Hướng dẫn tẩy trang mỗi tối.")
    original = prepare(PreparationRequest.model_validate(request_data)).input_version
    decision = {
        "status": "classified",
        "terminal_nodes": ["beauty.skincare.cleansing.makeup_removal"],
        "used_modalities": ["text"],
        "evidence": [
            {
                "node": "beauty.skincare.cleansing.makeup_removal",
                "source_id": "t0",
                "quote": "tẩy trang",
            }
        ],
    }
    body = client_for(backend_handler(decision)).post("/v2/analyze", json=request_data).json()
    assert body["analysis"]["status"] == "classified"
    assert body["analysis"]["input_version"] == original


def test_excessive_broad_routes_request_review_without_truncating_labels(request_data):
    request_data["content"]["text"] = "tẩy trang; laptop; nấu cơm; du lịch"
    nodes = ["beauty", "technology", "food", "travel"]
    route = {
        "status": "classified",
        "terminal_nodes": nodes,
        "used_modalities": ["text"],
        "evidence": [
            {"node": n, "source_id": "t0", "quote": q}
            for n, q in zip(nodes, ["tẩy trang", "laptop", "nấu cơm", "du lịch"])
        ],
    }
    calls = []
    body = (
        client_for(backend_handler(routing=route, captured=calls))
        .post("/v2/analyze", json=request_data)
        .json()
    )
    assert len(calls) == 1
    assert body["analysis"]["status"] == "needs_review" and body["analysis"]["topic_paths"] == []
    assert "too_many_broad_topics" in body["processing_details"]["guard_issues"]
    assert body["processing_details"]["stages"][0]["raw_terminal_nodes"] == nodes


def test_output_budget_signal_requests_review_without_using_partial_json_labels(request_data):
    original = backend_handler()
    calls = []
    fragment = '{"status":"classified","terminal_nodes":["beauty"],"evidence":['

    def handler(request):
        response = original(request)
        if request.url.path == "/api/chat":
            calls.append(request)
            body = response.json()
            body.update(done_reason="length", eval_count=512, message={"content": fragment})
            return httpx.Response(200, json=body)
        return response

    response = client_for(handler).post("/v2/analyze", json=request_data)
    assert response.status_code == 200 and len(calls) == 1
    body = response.json()
    assert body["analysis"]["status"] == "needs_review" and body["analysis"]["topic_paths"] == []
    assert body["processing_details"]["guard_issues"] == ["model_output_budget_exhausted"]
    stage = body["processing_details"]["stages"][0]
    assert stage["decision_origin"] == "output_budget_guard"
    assert stage["metrics"]["raw_model_output"] == fragment
