import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from kol.annotation_provider import ClaudeAnnotator, ClaudeSettings, ProviderError
from kol.dataset_annotation import Journal, annotate, output_lock, read_inputs
from kol.media_pipeline import Pipeline
from kol.multimodal import PreparationRequest, TopicAnalysis, digest, prepare
from kol.ollama_service import OllamaSettings, create_app
from kol.taxonomy import load_taxonomy
from kol.taxonomy_evolution import EvolutionSettings
from kol.v2_events import ProcessingPolicy


def content(index=0):
    return PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": str(index),
                "creator_id": "creator",
                "source_revision": "r1",
                "data_origin": "synthetic",
                "content_type": "post",
                "published_at": "2026-12-19T00:00:00Z",
                "text": "Hướng dẫn chăm sóc da.",
            }
        }
    )


def local_result(request, tree):
    prepared = prepare(request)
    analysis = TopicAnalysis(
        content_key=prepared.content_key,
        input_version=prepared.input_version,
        taxonomy_id=tree.taxonomy_id,
        taxonomy_version=tree.version,
        status="classified",
        topic_paths=[["beauty", "beauty.skincare"]],
        model_version="mock/local-v1",
        used_modalities=["text"],
    )
    return {"analysis": analysis.model_dump(mode="json"), "backend": "ollama", "model": "mock"}


class PreparedPipeline:
    def run(self, request, policy, *, prepare_only):
        assert prepare_only
        return {
            "request": request.model_dump(mode="json"),
            "stages": [],
            "service_release": "mock/preparation-v1",
        }


def run_batch(tmp_path, requests, claude, **kwargs):
    return annotate(
        requests,
        tmp_path,
        policy=ProcessingPolicy(taxonomy_version="draft-0.2"),
        provider="claude-local",
        api_cap=kwargs.pop("api_cap", 10),
        pipeline=PreparedPipeline(),
        claude=claude,
        local=kwargs.pop("local", local_result),
        fingerprint="fixed",
        **kwargs,
    )


def test_quota_circuit_persists_and_resume_does_not_duplicate(tmp_path):
    class Claude:
        settings = SimpleNamespace(credential="secret")
        calls = 0

        def payload(self, request, tree):
            return {}

        def infer(self, *args):
            self.calls += 1
            raise ProviderError("api_http_429", quota=True)

    claude = Claude()
    first = run_batch(tmp_path, [content(0), content(1)], claude, limit=1)
    second = run_batch(tmp_path, [content(0), content(1)], claude, limit=10)
    assert first["proposal"] == 1 and second["proposal"] == 2
    assert second["api_attempts_reserved"] == 1 and claude.calls == 1
    proposals = [
        json.loads(line) for line in (tmp_path / "proposals.jsonl").read_text().splitlines()
    ]
    assert all(p["selection"]["fallback_reason"] == "api_http_429" for p in proposals)
    assert all(p["review_status"] == "pending" for p in proposals)


def test_durable_budget_and_unfinished_attempt_never_repeat_http(tmp_path):
    request = content()
    key = digest({"content_key": request.content.content_key, "source_revision": "r1"})
    journal = Journal(tmp_path, "fixed")
    journal.item(key)
    journal.reserve(key)
    journal.conn.close()  # Simulate interruption immediately after durable reservation.
    claude = SimpleNamespace(settings=SimpleNamespace(credential="secret"))
    result = run_batch(tmp_path, [request, content(1)], claude, api_cap=1)
    assert result["proposal"] == 2 and result["api_attempts_reserved"] == 1
    rows = [json.loads(line) for line in (tmp_path / "proposals.jsonl").read_text().splitlines()]
    assert rows[0]["selection"]["fallback_reason"] == "previous_api_attempt_without_saved_proposal"
    assert rows[1]["selection"]["fallback_reason"] == "api_request_budget_exhausted"


def test_no_credentials_falls_back_without_reserving_api(tmp_path):
    claude = SimpleNamespace(settings=SimpleNamespace(credential=""))
    result = run_batch(tmp_path, [content()], claude)
    assert result["proposal"] == 1 and result["api_attempts_reserved"] == 0


def test_automatic_labels_need_no_review_and_continue_after_api_error(tmp_path):
    class Claude:
        settings = SimpleNamespace(credential="secret")
        calls = 0

        def payload(self, *args):
            return {}

        def infer(self, *args):
            self.calls += 1
            raise ProviderError("api_http_403")

    claude = Claude()
    result = run_batch(tmp_path, [content(), content(1)], claude, automatic=True)
    assert result["proposal"] == 2 and result["error"] == 0
    assert claude.calls == 1
    assert result["classification_statuses"] == {"classified": 2}
    labels = [json.loads(line) for line in (tmp_path / "labels.jsonl").read_text().splitlines()]
    assert all(row["review_status"] == "not_requested" for row in labels)
    assert all(row["label_acceptance"] == "automatic" for row in labels)
    assert all(row["label_origin"] == "llm_proposal" for row in labels)
    assert all(row["selection"]["fallback_reason"] == "api_http_403" for row in labels)


def test_invalid_api_item_falls_back_locally_without_disabling_next_api_item(tmp_path):
    class Claude:
        settings = SimpleNamespace(credential="secret")
        calls = 0

        def payload(self, *args):
            return {}

        def infer(self, request, tree, body):
            self.calls += 1
            if self.calls == 1:
                raise ProviderError("api_invalid_result")
            return {**local_result(request, tree), "backend": "claude"}

    claude = Claude()
    result = run_batch(tmp_path, [content(), content(1)], claude, automatic=True)
    assert result["proposal"] == 2 and result["api_attempts_reserved"] == 2
    assert result["claude_disabled_reason"] is None
    rows = [json.loads(line) for line in (tmp_path / "labels.jsonl").read_text().splitlines()]
    assert rows[0]["selection"]["used"] == "ollama"
    assert rows[1]["selection"]["used"] == "claude"


def test_preparation_without_stt_does_not_download_video():
    request = content()
    request = PreparationRequest.model_validate(
        {
            "content": {
                **request.content.model_dump(mode="json"),
                "media": [
                    {
                        "media_id": "video",
                        "kind": "video",
                        "status": "pending",
                        "source_uri": "drive://unused",
                        "sha256": "a" * 64,
                        "reason": "awaiting_drive_download",
                    }
                ],
            }
        }
    )

    def handler(request):
        if request.url.path == "/ready":
            return httpx.Response(200, json={"status": "ready"})
        return httpx.Response(200, json={"taxonomy_version": "draft-0.2"})

    def no_drive():
        pytest.fail("Video should not download when dataset STT is disabled")

    with httpx.Client(base_url="http://ai/", transport=httpx.MockTransport(handler)) as client:
        result = Pipeline(client=client, drive_factory=no_drive).run(
            request, ProcessingPolicy(stt=False), prepare_only=True
        )
    assert result["request"]["content"]["media"][0]["status"] == "pending"
    assert result["stages"][0]["reason"] == "stt_disabled_video_not_required"


def test_auth_error_stops_batch_without_automatic_local_fallback(tmp_path):
    class Claude:
        settings = SimpleNamespace(credential="secret")

        def payload(self, *args):
            return {}

        def infer(self, *args):
            raise ProviderError("api_http_403")

    def local(*args):
        pytest.fail("Authentication errors are not quota")

    result = run_batch(tmp_path, [content(), content(1)], Claude(), local=local)
    assert result["proposal"] == 0 and result["error"] == 1
    assert result["attempted_this_invocation"] == 1
    assert "secret" not in (tmp_path / "errors.jsonl").read_text()


def test_cached_preparation_reused_after_local_failure_and_result_identity_checked(tmp_path):
    claude = SimpleNamespace(settings=SimpleNamespace(credential=""))

    def wrong_identity(request, tree):
        result = local_result(request, tree)
        result["analysis"]["content_key"] = "a" * 64
        return result

    failed = run_batch(tmp_path, [content()], claude, local=wrong_identity)
    assert failed["error"] == 1 and failed["proposal"] == 0
    result = run_batch(tmp_path, [content()], claude)
    assert result["error"] == 0 and result["proposal"] == 1


def test_resume_changed_configuration_rejected_and_output_locked(tmp_path):
    journal = Journal(tmp_path, "original")
    journal.conn.close()
    with pytest.raises(ValueError, match="changed"):
        Journal(tmp_path, "modified")
    with output_lock(tmp_path):
        with pytest.raises(FileExistsError):
            with output_lock(tmp_path):
                pytest.fail("Concurrent output writer")
    assert not (tmp_path / "annotation.lock").exists()


def test_raw_input_quarantines_missing_metadata_and_deduplicates(tmp_path):
    raw = content().content.model_dump(mode="json")
    path = tmp_path / "content.jsonl"
    rows = [
        raw,
        raw,
        {**raw, "source_id": "bad", "creator_id": None},
        {**raw, "source_revision": "r2"},
    ]
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    requests, quarantine = read_inputs([(path, True)])
    assert len(requests) == 0 and len(quarantine) == 2


@pytest.mark.parametrize("status,quota", [(429, True), (402, True), (403, False), (500, False)])
def test_provider_http_classification_and_no_retry(status, quota):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, text="secret provider detail")

    provider = ClaudeAnnotator(
        ClaudeSettings(credential="secret"), "data/raw", httpx.MockTransport(handler)
    )
    request, tree = content(), load_taxonomy()
    with pytest.raises(ProviderError) as captured:
        provider.infer(request, tree, provider.payload(request, tree))
    assert captured.value.quota == quota and len(calls) == 1
    assert "secret" not in str(captured.value)


@pytest.mark.parametrize(
    "quote,expected", [("chăm sóc da", "classified"), ("invented evidence", "needs_review")]
)
@pytest.mark.parametrize("fenced", [False, True])
def test_provider_evidence_and_feature_payload(quote, expected, fenced):
    def handler(request):
        body = json.loads(request.content)
        assert "creator" not in body["messages"][0]["content"][0]["text"]
        decision_text = json.dumps(
            {
                "status": "classified",
                "terminal_nodes": ["beauty.skincare"],
                "used_modalities": ["text"],
                "evidence": [{"node": "beauty.skincare", "source_id": "t0", "quote": quote}],
            }
        )
        if fenced:
            decision_text = "```json\n" + decision_text + "\n```"
        return httpx.Response(
            200,
            json={
                "model": "reported-alias",
                "stop_reason": "end_turn",
                "content": [
                    {
                        "type": "text",
                        "text": decision_text,
                    }
                ],
                "usage": {"input_tokens": 123, "output_tokens": 45},
            },
        )

    provider = ClaudeAnnotator(
        ClaudeSettings(credential="secret"), "data/raw", httpx.MockTransport(handler)
    )
    request, tree = content(), load_taxonomy()
    result = provider.infer(request, tree, provider.payload(request, tree))
    assert result["analysis"]["status"] == expected
    assert "secret" not in json.dumps(result)
    assert result["reported_model"] == "reported-alias"


def test_prepare_only_never_calls_classifier():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        if request.url.path == "/ready":
            return httpx.Response(200, json={"status": "ready"})
        if request.url.path == "/v2/capabilities":
            return httpx.Response(200, json={"taxonomy_version": "draft-0.2"})
        pytest.fail("Preparation-only unexpectedly invoked classification")

    with httpx.Client(base_url="http://ai/", transport=httpx.MockTransport(handler)) as client:
        bundle = Pipeline(client=client).run(content(), ProcessingPolicy(), prepare_only=True)
    assert paths == ["/ready", "/v2/capabilities"]
    assert "result" not in bundle and bundle["request"]["content"]["text"]


def test_dataset_request_does_not_observe_or_mutate_taxonomy(tmp_path, monkeypatch):
    from kol.taxonomy_evolution import EvolutionStore

    observed = []
    monkeypatch.setattr(EvolutionStore, "observe", lambda *args: observed.append(True))

    def handler(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.21"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "llama3.2:3b", "digest": "a" * 64}]}
            )
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "done": True,
                "done_reason": "stop",
                "message": {
                    "content": json.dumps(
                        {
                            "status": "out_of_taxonomy",
                            "terminal_nodes": [],
                            "used_modalities": ["text"],
                            "evidence": [],
                        }
                    )
                },
            },
        )

    client = TestClient(
        create_app(
            OllamaSettings(),
            httpx.MockTransport(handler),
            evolution_settings=EvolutionSettings(enabled=True, path=tmp_path / "tree.sqlite3"),
        )
    )
    response = client.post(
        "/v2/analyze-content?observe_taxonomy=false&taxonomy_version=draft-0.2",
        json=content().model_dump(mode="json"),
    )
    assert response.status_code == 200, response.text
    assert not observed
    assert response.json()["evolution"] is None
