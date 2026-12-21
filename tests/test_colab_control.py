import json
import os

import pytest

from kol.colab_control import (
    SCOPE,
    LoginFailure,
    api_get,
    authorized_session,
    complete_login,
    protect,
)


class Response:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class Session:
    def __init__(self, response):
        self.response = response

    def get(self, url, **kwargs):
        assert url.startswith("https://colaboratory.googleapis.com/v1beta/")
        assert kwargs == {"timeout": 30, "allow_redirects": False}
        return self.response


def test_probe_excludes_runtime_connection_tokens():
    response = Response(
        {"runtimes": [{"name": "runtimes/test", "connectionInfo": {"token": "SECRET"}}]}
    )
    result = api_get(Session(response), "runtimes")
    assert result["runtime_names"] == ["runtimes/test"]
    assert "SECRET" not in str(result)


def test_probe_error_does_not_disclose_provider_body():
    response = Response(
        {"error": {"message": "SECRET", "details": [{"reason": "SERVICE_DISABLED"}]}}
    )
    response.status_code = 403
    result = api_get(Session(response), "runtimes")
    assert result == {"ok": False, "http_status": 403, "reason": "SERVICE_DISABLED"}


def test_probe_blocks_mutation_and_arbitrary_urls():
    with pytest.raises(ValueError):
        api_get(None, "runtimes/test:execute")


def user_token():
    return {
        "token": "synthetic-old",
        "refresh_token": "synthetic-refresh",
        "client_id": "synthetic-client",
        "client_secret": "synthetic-client-secret",
        "token_uri": "https://oauth2.googleapis.com/token",
        "scopes": [SCOPE],
        "expiry": "2000-01-01T00:00:00Z",
    }


def test_user_oauth_transport_refreshes_and_preserves_encrypted_store(tmp_path, monkeypatch):
    pytest.importorskip("requests_oauthlib")
    import requests

    path = tmp_path / "token.dpapi"
    path.write_text(json.dumps(user_token()))
    saved = []

    def fake_protect(value, decrypt=False):
        if decrypt:
            return value
        saved.append(json.loads(value))
        return b"synthetic-encrypted-store"

    monkeypatch.setattr("kol.colab_control.protect", fake_protect)
    calls = []

    def request(self, method, url, **kwargs):
        calls.append((method, url))
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        if url == "https://oauth2.googleapis.com/token":
            assert method == "POST" and self.verify is True and kwargs.get("verify") is not False
            assert kwargs["data"]["grant_type"] == "refresh_token"
            body = {"access_token": "synthetic-new", "expires_in": 3600, "token_type": "Bearer"}
        else:
            assert url == "https://colaboratory.googleapis.com/v1beta/runtimes"
            assert kwargs["headers"]["Authorization"] == "Bearer synthetic-new"
            assert "synthetic-client-secret" not in str(kwargs)
            body = {"runtimes": []}
        response._content = json.dumps(body).encode()
        return response

    monkeypatch.setattr(requests.Session, "request", request)
    with authorized_session(path) as session:
        assert api_get(session, "runtimes")["ok"]
    assert len(calls) == 2
    assert saved[0]["token"] == "synthetic-new"
    assert saved[0]["refresh_token"] == "synthetic-refresh"
    assert saved[0]["scopes"] == [SCOPE]
    assert path.read_bytes() == b"synthetic-encrypted-store"


@pytest.mark.parametrize(
    "change", [{"scopes": ["openid"]}, {"token_uri": "https://example.org/token"}]
)
def test_user_oauth_rejects_scope_or_endpoint_before_network(tmp_path, monkeypatch, change):
    pytest.importorskip("requests_oauthlib")
    path = tmp_path / "token.dpapi"
    path.write_text(json.dumps({**user_token(), **change}))
    monkeypatch.setattr("kol.colab_control.protect", lambda value, **kwargs: value)
    with pytest.raises(RuntimeError):
        authorized_session(path)


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI token storage")
def test_token_is_encrypted_and_decryptable_by_current_user():
    encrypted = protect(b"synthetic-test-token")
    assert b"synthetic-test-token" not in encrypted
    assert protect(encrypted, decrypt=True) == b"synthetic-test-token"


class Flow:
    def __init__(self, scopes):
        from types import SimpleNamespace

        self.scopes = scopes
        self.oauth2session = SimpleNamespace(scope=None)

    def fetch_token(self, **kwargs):
        assert kwargs == {"code": "synthetic-code", "timeout": 30}
        return {"scope": self.scopes}

    @property
    def credentials(self):
        from google.oauth2.credentials import Credentials

        return Credentials("synthetic-token", scopes=self.oauth2session.scope)


@pytest.mark.parametrize("scopes", [SCOPE + " openid", [SCOPE, "openid"]])
def test_login_normalizes_actual_granted_scope_format(scopes, tmp_path, monkeypatch):
    saved = []
    monkeypatch.setattr("kol.colab_control.save_token", lambda path, creds: saved.append(creds))
    complete_login(Flow(scopes), "synthetic-code", tmp_path / "token.dpapi")
    assert saved[0].has_scopes([SCOPE])


def test_login_rejects_missing_scope_without_writing_token(tmp_path):
    with pytest.raises(LoginFailure) as error:
        complete_login(Flow("openid"), "synthetic-code", tmp_path / "token.dpapi")
    assert error.value.stage == "scope_validation"
    assert not (tmp_path / "token.dpapi").exists()


def test_login_exchange_error_excludes_sensitive_exception_text(tmp_path):
    class Rejected(Exception):
        error = "invalid_grant"

    class RejectedFlow(Flow):
        def fetch_token(self, **kwargs):
            raise Rejected("SECRET authorization code or provider body")

    with pytest.raises(LoginFailure) as error:
        complete_login(RejectedFlow(SCOPE), "synthetic-code", tmp_path / "token.dpapi")
    assert error.value.reason == "invalid_grant"
    assert error.value.stage == "token_exchange"
    assert "SECRET" not in str(error.value)


def test_login_storage_failure_is_distinguished_from_google_rejection(tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("SECRET")

    monkeypatch.setattr("kol.colab_control.save_token", fail)
    with pytest.raises(LoginFailure) as error:
        complete_login(Flow([SCOPE]), "synthetic-code", tmp_path / "token.dpapi")
    assert error.value.stage == "token_storage"
    assert error.value.reason == "windows_token_storage_failed"
