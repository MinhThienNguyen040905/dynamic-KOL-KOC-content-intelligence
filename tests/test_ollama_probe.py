import io
import json

import pytest

from kol.ollama_probe import check


def install_metadata(monkeypatch, version="0.40.21", models=None):
    calls = []
    data = {
        "/api/version": {"version": version},
        "/api/tags": {"models": models or [{"name": "vision:test", "digest": "abc"}]},
    }

    class Opener:
        def open(self, request, timeout):
            path = request.full_url.removeprefix("http://100.64.0.10:11434")
            calls.append(path)
            assert timeout == 10
            return io.BytesIO(json.dumps(data[path]).encode())

    monkeypatch.setattr("kol.ollama_probe.build_opener", lambda *args: Opener())
    return calls


def test_probe_checks_metadata_without_loading_or_pulling_models(monkeypatch):
    calls = install_metadata(monkeypatch)
    result = check("http://100.64.0.10:11434", ["vision:test", "vision:test", ""])
    assert result == {"status": "ready", "version": "0.40.21", "models": ["vision:test"]}
    assert calls == ["/api/version", "/api/tags"]


def test_missing_model_fails_before_pipeline_start(monkeypatch):
    install_metadata(monkeypatch)
    with pytest.raises(ValueError, match="Models missing.*text:test"):
        check("http://100.64.0.10:11434", ["text:test", "vision:test"])


@pytest.mark.parametrize("version", ["0.40.20", "invalid"])
def test_probe_rejects_incompatible_version(monkeypatch, version):
    calls = install_metadata(monkeypatch, version)
    with pytest.raises(ValueError, match="0.40.21"):
        check("http://100.64.0.10:11434", ["vision:test"])
    assert calls == ["/api/version"]


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/model",
        "http://user:secret@100.64.0.10",
        "http://100.64.0.10?token=x",
        "http://100.64.0.10/#x",
    ],
)
def test_probe_rejects_credentials_and_non_api_urls_without_network(monkeypatch, url):
    calls = install_metadata(monkeypatch)
    with pytest.raises(ValueError, match="without credentials"):
        check(url, ["vision:test"])
    assert not calls
