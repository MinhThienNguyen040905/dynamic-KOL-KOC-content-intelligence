import hashlib
import json
from types import SimpleNamespace

import httpx
import pytest

from kol.beeknoee_annotation import BeeknoeeAnnotator, BeeknoeeError, BeeknoeeSettings
from kol.dataset_annotation import Journal, annotate
from kol.multimodal import PreparationRequest, TopicAnalysis, digest, prepare
from kol.taxonomy import load_taxonomy
from kol.v2_events import ProcessingPolicy


def request_data():
    return PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": "bee-test",
                "creator_id": "private-creator",
                "source_revision": "r1",
                "published_at": "2026-12-19T00:00:00Z",
                "content_type": "post",
                "data_origin": "synthetic",
                "text": "Hướng dẫn chăm sóc da.",
            }
        }
    )


def decision():
    return {
        "status": "classified",
        "terminal_nodes": ["beauty.skincare"],
        "used_modalities": ["text"],
        "evidence": [{"node": "beauty.skincare", "source_id": "t0", "quote": "chăm sóc da"}],
    }


def answer(content=None, finish="stop"):
    return {
        "model": BeeknoeeSettings.model,
        "choices": [
            {"finish_reason": finish, "message": {"content": json.dumps(content or decision())}}
        ],
        "usage": {"prompt_tokens": 100, "completion_tokens": 50},
    }


def test_beeknoee_settings_validate_host_and_hide_credential(tmp_path, monkeypatch):
    for name in (
        "BEEKNOEE_API_KEY",
        "BEEKNOEE_MODEL",
        "BEEKNOEE_BASE_URL",
        "BEEKNOEE_MAX_REQUESTS",
    ):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / "bee.env"
    path.write_text("BEEKNOEE_API_KEY=secret\nGROQ_API_KEY=unrelated\n", encoding="utf-8")
    config = BeeknoeeSettings.load(path)
    assert config.model == "bee-tok/deepseek-v4.1-flash-1214"
    assert config.credential == "secret"
    assert "secret" not in repr(config) + json.dumps(config.public)
    for base in (
        "http://platform.beeknoee.com/v1",
        "https://evil.example/v1",
        "https://platform.beeknoee.com/v1?secret=x",
        "https://user:pass@platform.beeknoee.com/v1",
    ):
        path.write_text("BEEKNOEE_BASE_URL=" + base, encoding="utf-8")
        with pytest.raises(ValueError):
            BeeknoeeSettings.load(path)


def test_beeknoee_uses_json_chat_and_real_normalized_image(tmp_path):
    from PIL import Image

    photo = tmp_path / "image.jpg"
    Image.new("RGB", (8, 8), "white").save(photo)
    request = request_data()
    request = PreparationRequest.model_validate(
        {
            "content": {
                **request.content.model_dump(mode="json"),
                "media": [
                    {
                        "media_id": "photo",
                        "kind": "image",
                        "status": "ready",
                        "storage_uri": photo.as_uri(),
                        "sha256": hashlib.sha256(photo.read_bytes()).hexdigest(),
                    }
                ],
            }
        }
    )
    calls = []

    def handler(http_request):
        calls.append(http_request)
        assert http_request.url.path == "/v1/chat/completions"
        assert http_request.headers["authorization"] == "Bearer secret"
        body = json.loads(http_request.content)
        assert body["model"] == BeeknoeeSettings.model and body["stream"]
        assert "temperature" not in body
        user = body["messages"][1]["content"]
        assert user[2]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        assert "private-creator" not in json.dumps(user)
        assert "storage_uri" not in json.dumps(user)
        return httpx.Response(200, json=answer())

    provider = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"), tmp_path, httpx.MockTransport(handler)
    )
    result = provider.infer(request, load_taxonomy(), provider.payload(request, load_taxonomy()))
    assert len(calls) == 1 and result["backend"] == "beeknoee"
    assert result["analysis"]["topic_paths"] == [["beauty", "beauty.skincare"]]
    assert "secret" not in json.dumps(result)


@pytest.mark.parametrize(
    "finished,done,expected",
    [
        ("stop", True, "classified"),
        ("length", True, "beeknoee_incomplete_output"),
        ("stop", False, "beeknoee_incomplete_output"),
    ],
)
def test_beeknoee_sse_requires_finish_and_done(finished, done, expected):
    text = json.dumps(decision())
    chunks = [
        {
            "model": BeeknoeeSettings.model,
            "choices": [
                {"index": 0, "delta": {"content": text[:20], "reasoning_content": "ignored"}}
            ],
        },
        {
            "model": BeeknoeeSettings.model,
            "choices": [{"index": 0, "delta": {"content": text[20:]}, "finish_reason": finished}],
            "usage": {"prompt_tokens": 100},
        },
    ]
    stream = "\n\n".join("data: " + json.dumps(c) for c in chunks) + "\n\n"
    if done:
        stream += "data: [DONE]\n\n"
    provider = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"),
        "data/raw",
        httpx.MockTransport(
            lambda request: httpx.Response(
                200, text=stream, headers={"content-type": "text/event-stream"}
            )
        ),
    )
    request, tree = request_data(), load_taxonomy()
    if expected == "classified":
        result = provider.infer(request, tree, provider.payload(request, tree))
        assert result["analysis"]["status"] == expected
        assert result["usage"] == {"prompt_tokens": 100}
    else:
        with pytest.raises(BeeknoeeError, match=expected):
            provider.infer(request, tree, provider.payload(request, tree))


@pytest.mark.parametrize("status", [302, 401, 402, 429, 500])
def test_beeknoee_no_redirect_retry_or_error_body_leak(status):
    calls = []

    def fail(request):
        calls.append(request)
        return httpx.Response(
            status,
            text="secret provider detail",
            headers={"location": "https://evil.example/", "retry-after": "30"},
        )

    provider = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"), "data/raw", httpx.MockTransport(fail)
    )
    request, tree = request_data(), load_taxonomy()
    with pytest.raises(BeeknoeeError) as exc:
        provider.infer(request, tree, provider.payload(request, tree))
    assert len(calls) == 1
    assert exc.value.quota == (status in (402, 429))
    assert "secret" not in str(exc.value)


def test_beeknoee_bad_quote_is_review_and_wrong_model_is_rejected():
    bad = decision()
    bad["evidence"][0]["quote"] = "invented evidence"
    provider = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"),
        "data/raw",
        httpx.MockTransport(lambda request: httpx.Response(200, json=answer(bad))),
    )
    request, tree = request_data(), load_taxonomy()
    result = provider.infer(request, tree, provider.payload(request, tree))
    assert result["analysis"]["status"] == "needs_review"
    response = answer()
    response["model"] = "different-model"
    provider.transport = httpx.MockTransport(lambda request: httpx.Response(200, json=response))
    with pytest.raises(BeeknoeeError, match="model_mismatch"):
        provider.infer(request, tree, provider.payload(request, tree))


class PreparedPipeline:
    def run(self, request, policy, *, prepare_only):
        return {"request": request.model_dump(mode="json"), "stages": [], "service_release": "mock"}


def local(request, tree):
    prepared = prepare(request)
    analysis = TopicAnalysis(
        content_key=prepared.content_key,
        input_version=prepared.input_version,
        taxonomy_id=tree.taxonomy_id,
        taxonomy_version=tree.version,
        status="classified",
        topic_paths=[["beauty", "beauty.skincare"]],
        used_modalities=["text"],
        model_version="mock",
    )
    return {"analysis": analysis.model_dump(mode="json"), "backend": "ollama", "model": "mock"}


def batch(output, requests, bee=None, cap=10):
    return annotate(
        requests,
        output,
        policy=ProcessingPolicy(taxonomy_version="draft-0.2"),
        provider="claude-local",
        api_cap=10,
        claude=SimpleNamespace(settings=SimpleNamespace(credential="")),
        pipeline=PreparedPipeline(),
        local=local,
        fingerprint="unchanged-base",
        automatic=True,
        beeknoee=bee,
        beeknoee_api_cap=cap,
    )


def test_beeknoee_extension_keeps_old_results_and_is_first_provider(tmp_path):
    old = request_data()
    batch(tmp_path, [old])
    before = (tmp_path / "labels.jsonl").read_text().splitlines()[0]
    new = PreparationRequest.model_validate(
        {"content": {**old.content.model_dump(mode="json"), "source_id": "new-bee"}}
    )
    bee = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"),
        "data/raw",
        httpx.MockTransport(lambda request: httpx.Response(200, json=answer())),
    )
    result = batch(tmp_path, [old, new], bee)
    assert result["proposal"] == 2 and result["beeknoee_api_attempts_reserved"] == 1
    lines = (tmp_path / "labels.jsonl").read_text().splitlines()
    assert lines[0] == before
    assert json.loads(lines[1])["result"]["backend"] == "beeknoee"
    assert json.loads(lines[1])["selection"]["fallback_reason"] is None
    with pytest.raises(ValueError, match="configured Beeknoee"):
        batch(tmp_path, [old, new])


def test_beeknoee_partial_attempt_and_quota_fall_back_without_repeat(tmp_path):
    request = request_data()
    journal = Journal(tmp_path, "unchanged-base")
    key = digest(
        {
            "content_key": request.content.content_key,
            "source_revision": request.content.source_revision,
        }
    )
    journal.item(key)
    journal.reserve_secondary(key, "beeknoee", "label", 10)
    journal.conn.close()
    bee = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"),
        "data/raw",
        httpx.MockTransport(lambda request: pytest.fail("Must not repeat reserved request")),
    )
    result = batch(tmp_path, [request], bee)
    assert result["proposal"] == 1 and result["beeknoee_api_attempts_reserved"] == 1
    row = json.loads((tmp_path / "labels.jsonl").read_text())
    assert row["result"]["backend"] == "ollama"
    assert (
        row["selection"]["beeknoee_fallback_reason"]
        == "previous_beeknoee_attempt_without_saved_proposal"
    )


def test_beeknoee_exhausted_quota_keeps_processing_locally(tmp_path):
    request = request_data()
    second = PreparationRequest.model_validate(
        {"content": {**request.content.model_dump(mode="json"), "source_id": "second"}}
    )
    calls = []

    def exhausted(http_request):
        calls.append(http_request)
        return httpx.Response(402, text="secret billing error")

    bee = BeeknoeeAnnotator(
        BeeknoeeSettings(credential="secret"), "data/raw", httpx.MockTransport(exhausted)
    )
    result = batch(tmp_path, [request, second], bee)
    assert len(calls) == 1 and result["proposal"] == 2 and result["error"] == 0
    assert result["beeknoee_disabled_reason"] == "beeknoee_http_402"
    assert result["beeknoee_api_attempts_reserved"] == 1
    assert "secret" not in (tmp_path / "labels.jsonl").read_text()
