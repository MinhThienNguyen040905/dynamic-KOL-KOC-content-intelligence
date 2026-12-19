import hashlib
import json
from types import SimpleNamespace

import httpx
import pytest

from kol.dataset_annotation import Journal, annotate
from kol.groq_annotation import GroqAnnotator, GroqError, GroqSettings
from kol.multimodal import PreparationRequest, TopicAnalysis, prepare
from kol.taxonomy import load_taxonomy
from kol.v2_events import ProcessingPolicy


def request_data(index=0):
    return PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": str(index),
                "source_revision": "r1",
                "creator_id": "private-creator",
                "content_type": "post",
                "data_origin": "synthetic",
                "published_at": "2026-12-19T00:00:00Z",
                "text": "Hướng dẫn chăm sóc da.",
            }
        }
    )


def handler(request):
    body = json.loads(request.content)
    payload = json.loads(body["messages"][1]["content"][0]["text"])
    node = "beauty" if payload["stage"] == "route" else "beauty.skincare"
    return httpx.Response(
        200,
        json={
            "model": body["model"],
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": json.dumps(
                            {
                                "status": "classified",
                                "terminal_nodes": [node],
                                "used_modalities": ["text"],
                                "evidence": [
                                    {"node": node, "source_id": "t0", "quote": "chăm sóc da"}
                                ],
                            }
                        )
                    },
                }
            ],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
        },
    )


def test_groq_settings_only_reads_authorized_key_and_separate_model(tmp_path, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("ANNOTATION_GROQ_MODEL", raising=False)
    path = tmp_path / "config.env"
    path.write_text(
        "GROQ_API_KEY=secret\nCOMMENT_GROQ_MODEL=openai/gpt-oss-20b\n"
        "COMMENT_API_KEY=unrelated-secret\n",
        encoding="utf-8",
    )
    config = GroqSettings.load(path)
    assert config.model == "qwen/qwen3.8-27b" and config.credential == "secret"
    assert "secret" not in repr(config) + json.dumps(config.public)


def test_groq_route_refine_checks_reservations_and_real_image_bytes(tmp_path):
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
    reservations, calls = [], []

    def capture(http_request):
        body = json.loads(http_request.content)
        content = body["messages"][1]["content"]
        payload = json.loads(content[0]["text"])
        assert reservations[-1] == payload["stage"]
        assert "private-creator" not in content[0]["text"]
        assert "storage_uri" not in content[0]["text"]
        assert content[2]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        assert body["reasoning_effort"] == "none"
        calls.append(payload["stage"])
        return handler(http_request)

    provider = GroqAnnotator(
        GroqSettings(credential="secret"), tmp_path, httpx.MockTransport(capture)
    )
    result = provider.infer(request, load_taxonomy(), reservations.append)
    assert reservations == calls == ["route", "refine"]
    assert result["analysis"]["topic_paths"] == [["beauty", "beauty.skincare"]]
    assert result["backend"] == "groq"
    assert result["usage"] == {"prompt_tokens": 200, "completion_tokens": 100}
    assert "secret" not in json.dumps(result)


@pytest.mark.parametrize(
    "status,retry,quota",
    [(429, "15", True), (429, "86400", True), (403, None, False), (500, None, False)],
)
def test_groq_http_error_no_hidden_retry_or_body_leak(status, retry, quota):
    calls, reserved = [], []

    def fail(request):
        calls.append(request)
        return httpx.Response(
            status, text="secret provider detail", headers={"retry-after": retry} if retry else {}
        )

    provider = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(fail)
    )
    with pytest.raises(GroqError) as exc:
        provider.infer(request_data(), load_taxonomy(), reserved.append)
    assert len(calls) == 1 and reserved == ["route"]
    assert exc.value.quota == quota
    assert exc.value.retry_after == (float(retry) if retry else None)
    assert "secret" not in str(exc.value)


def test_groq_incomplete_output_is_not_used():
    def incomplete(request):
        response = handler(request).json()
        response["choices"][0]["finish_reason"] = "length"
        return httpx.Response(200, json=response)

    provider = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(incomplete)
    )
    with pytest.raises(GroqError, match="groq_incomplete_output"):
        provider.infer(request_data(), load_taxonomy(), lambda stage: None)


def test_groq_paces_new_stage_from_provider_headers_without_retry(monkeypatch):
    from kol import groq_annotation

    waits, stages = [], []
    monkeypatch.setattr(groq_annotation.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(groq_annotation.time, "sleep", waits.append)

    def limited_headers(request):
        response = handler(request)
        response.headers.update(
            {"x-ratelimit-remaining-tokens": "0", "x-ratelimit-reset-tokens": "2s"}
        )
        return response

    provider = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(limited_headers)
    )
    result = provider.infer(request_data(), load_taxonomy(), stages.append)
    assert result["analysis"]["status"] == "classified"
    assert stages == ["route", "refine"] and waits == [2.0]


def test_groq_error_diagnostics_only_keep_fixed_category_and_numbers():
    def limit(request):
        return httpx.Response(
            429,
            json={
                "error": {"message": "Request too large secret: Limit 8000 Requested 9000 Used 100"}
            },
        )

    provider = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(limit)
    )
    with pytest.raises(GroqError) as exc:
        provider.infer(request_data(), load_taxonomy(), lambda stage: None)
    assert exc.value.limit_info == {
        "request_too_large": True,
        "limit": 8000,
        "requested": 9000,
        "used": 100,
    }
    assert "secret" not in str(exc.value) + json.dumps(exc.value.limit_info)


def test_groq_invalid_quote_returns_review_not_unverified_label():
    def wrong_quote(request):
        response = handler(request).json()
        decision = json.loads(response["choices"][0]["message"]["content"])
        decision["evidence"][0]["quote"] = "invented quote"
        response["choices"][0]["message"]["content"] = json.dumps(decision)
        return httpx.Response(200, json=response)

    provider = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(wrong_quote)
    )
    result = provider.infer(request_data(), load_taxonomy(), lambda stage: None)
    assert result["analysis"]["status"] == "needs_review"
    assert not result["analysis"]["topic_paths"]


class PreparedPipeline:
    def run(self, request, policy, *, prepare_only):
        return {"request": request.model_dump(mode="json"), "stages": [], "service_release": "mock"}


def local(request, tree):
    p = prepare(request)
    analysis = TopicAnalysis(
        content_key=p.content_key,
        input_version=p.input_version,
        taxonomy_id=tree.taxonomy_id,
        taxonomy_version=tree.version,
        model_version="mock",
        status="classified",
        used_modalities=["text"],
        topic_paths=[["beauty", "beauty.skincare"]],
    )
    return {"backend": "ollama", "analysis": analysis.model_dump(mode="json"), "model": "mock"}


def batch(output, requests, groq=None, cap=10):
    return annotate(
        requests,
        output,
        policy=ProcessingPolicy(taxonomy_version="draft-0.2"),
        provider="claude-local",
        api_cap=10,
        pipeline=PreparedPipeline(),
        claude=SimpleNamespace(settings=SimpleNamespace(credential="")),
        local=local,
        fingerprint="unchanged-base",
        automatic=True,
        groq=groq,
        groq_api_cap=cap,
    )


def test_existing_labels_preserved_when_groq_extension_added(tmp_path):
    batch(tmp_path, [request_data(0)])
    before = (tmp_path / "labels.jsonl").read_text().splitlines()[0]
    groq = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(handler)
    )
    result = batch(tmp_path, [request_data(0), request_data(1)], groq)
    assert result["proposal"] == 2 and result["groq_api_attempts_reserved"] == 2
    lines = (tmp_path / "labels.jsonl").read_text().splitlines()
    assert lines[0] == before
    assert json.loads(lines[1])["result"]["backend"] == "groq"
    journal = Journal(tmp_path, "unchanged-base")
    assert journal.get("fingerprint") == "unchanged-base"
    journal.conn.close()


@pytest.mark.parametrize("retry,disabled", [(15, False), (86400, True)])
def test_rate_limit_cooldown_and_daily_limit_persist(tmp_path, retry, disabled):
    calls = []

    def limit(request):
        calls.append(request)
        return httpx.Response(429, headers={"retry-after": str(retry)})

    groq = GroqAnnotator(GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(limit))
    result = batch(tmp_path, [request_data(0), request_data(1)], groq)
    assert result["proposal"] == 2 and result["error"] == 0 and len(calls) == 1
    assert bool(result["groq_disabled_reason"]) == disabled
    assert bool(result["groq_not_before"]) != disabled


def test_oversized_rate_request_does_not_disable_other_inputs(tmp_path):
    calls = []

    def first_too_large(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                429, json={"error": {"message": "Request too large: Limit 8000 Requested 9000"}}
            )
        return handler(request)

    groq = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(first_too_large)
    )
    result = batch(tmp_path, [request_data(0), request_data(1)], groq)
    assert result["proposal"] == 2 and len(calls) == 3
    assert result["groq_disabled_reason"] is None
    rows = [json.loads(line) for line in (tmp_path / "labels.jsonl").read_text().splitlines()]
    assert rows[0]["result"]["backend"] == "ollama"
    assert rows[1]["result"]["backend"] == "groq"


def test_partial_stage_budget_is_durable_and_not_repeated(tmp_path):
    calls = []

    def capture(request):
        calls.append(request)
        return handler(request)

    groq = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(capture)
    )
    result = batch(tmp_path, [request_data(0)], groq, cap=1)
    assert result["proposal"] == 1 and result["groq_api_attempts_reserved"] == 1
    assert len(calls) == 1
    assert result["groq_disabled_reason"] == "groq_request_budget_exhausted"
    batch(tmp_path, [request_data(0)], groq, cap=1)
    assert len(calls) == 1


def test_extension_configuration_change_rejected(tmp_path):
    groq = GroqAnnotator(
        GroqSettings(credential="secret"), "data/raw", httpx.MockTransport(handler)
    )
    batch(tmp_path, [request_data(0)], groq, cap=2)
    with pytest.raises(ValueError, match="extension changed"):
        batch(tmp_path, [request_data(0)], groq, cap=3)
    with pytest.raises(ValueError, match="requires the configured Groq"):
        batch(tmp_path, [request_data(0)])
