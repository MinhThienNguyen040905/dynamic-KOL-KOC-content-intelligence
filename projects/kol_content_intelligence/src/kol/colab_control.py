"""Standalone Colab REST connection trial; no runtime creation or code execution."""

import argparse
import base64
import ctypes
import html
import json
import os
import re
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SCOPE = "https://www.googleapis.com/auth/colaboratory"
SCOPES = ["openid", "https://www.googleapis.com/auth/userinfo.email", SCOPE]
BASE = "https://colaboratory.googleapis.com/v1beta/"
REDIRECT = "https://sdk.cloud.google.com/applicationdefaultauthcode.html"


class LoginFailure(Exception):
    def __init__(self, stage, reason):
        self.stage = stage
        self.reason = reason
        super().__init__(stage)


def scope_list(value):
    if isinstance(value, str):
        return value.split()
    return list(value or [])


def complete_login(flow, code, token_path):
    """Exchange once, check actual grants and store; never expose exception bodies."""
    try:
        flow.oauth2session.scope = None
        token = flow.fetch_token(code=code, timeout=30)
    except Exception as exc:
        error = getattr(exc, "error", None)
        safe_errors = {
            "invalid_grant",
            "invalid_client",
            "invalid_scope",
            "access_denied",
            "unauthorized_client",
            "invalid_request",
            "server_error",
            "temporarily_unavailable",
        }
        reason = error if error in safe_errors else "token_exchange_failed"
        raise LoginFailure("token_exchange", reason) from None
    try:
        granted = scope_list(token.get("scope"))
        if SCOPE not in granted:
            raise LoginFailure("scope_validation", "colab_scope_missing")
        # Credentials expects a sequence, not the space-separated wire-format string.
        flow.oauth2session.scope = granted
        credentials = flow.credentials
        if not credentials.has_scopes([SCOPE]):
            raise LoginFailure("scope_validation", "colab_scope_missing")
    except LoginFailure:
        raise
    except Exception:
        raise LoginFailure("scope_validation", "credentials_construction_failed") from None
    try:
        save_token(token_path, credentials)
    except Exception:
        raise LoginFailure("token_storage", "windows_token_storage_failed") from None


def protect(data, decrypt=False):
    """Windows DPAPI: only this Windows user can decrypt the local token."""
    if os.name != "nt":
        raise RuntimeError("This token store requires Windows DPAPI")

    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    target = Blob()
    crypt = ctypes.windll.crypt32
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise RuntimeError("Windows token encryption failed")
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree(ctypes.cast(target.data, ctypes.c_void_p))


def save_token(path, credentials):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".writing")
    temporary.write_bytes(protect(credentials.to_json().encode()))
    temporary.replace(path)


def load_credentials(path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if not path.exists():
        raise RuntimeError("Not signed in; run login first")
    info = json.loads(protect(path.read_bytes(), decrypt=True))
    credentials = Credentials.from_authorized_user_info(info)
    if not credentials.has_scopes([SCOPE]):
        raise RuntimeError("Colab scope missing; run login again")
    if not credentials.valid:
        try:
            credentials.refresh(Request())
        except Exception:
            raise RuntimeError("Token refresh failed; sign in again") from None
        save_token(path, credentials)
    return credentials


def authorized_session(path):
    """User OAuth2 transport; no service-account signing dependency is needed."""
    from requests_oauthlib import OAuth2Session

    if not path.exists():
        raise RuntimeError("Not signed in; run login first")
    info = json.loads(protect(path.read_bytes(), decrypt=True))
    scopes = scope_list(info.get("scopes"))
    if SCOPE not in scopes:
        raise RuntimeError("Colab scope missing; run login again")
    endpoint = "https://oauth2.googleapis.com/token"
    if info.get("token_uri") != endpoint:
        raise RuntimeError("Unexpected OAuth token endpoint")
    if not all(info.get(k) for k in ("client_id", "client_secret", "refresh_token")):
        raise RuntimeError("Incomplete user OAuth credentials; run login again")
    expiry = datetime.fromisoformat(
        info.get("expiry", "1970-01-01T00:00:00Z").replace("Z", "+00:00")
    )
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    def persist(token):
        granted = scope_list(token.get("scope", scopes))
        if SCOPE not in granted:
            raise RuntimeError("Refreshed token lacks Colab scope")
        updated = {
            **info,
            "token": token["access_token"],
            "refresh_token": token.get("refresh_token") or info["refresh_token"],
            "scopes": granted,
            "expiry": datetime.fromtimestamp(token["expires_at"], timezone.utc).isoformat(),
        }
        temporary = path.with_suffix(".writing")
        temporary.write_bytes(protect(json.dumps(updated).encode()))
        temporary.replace(path)
        info.update(updated)

    session = OAuth2Session(
        client_id=info["client_id"],
        scope=scopes,
        token={
            "access_token": info.get("token", ""),
            "refresh_token": info["refresh_token"],
            "token_type": "Bearer",
            "expires_at": expiry.timestamp() - 60,
        },
        auto_refresh_url=endpoint,
        auto_refresh_kwargs={
            "client_id": info["client_id"],
            "client_secret": info["client_secret"],
        },
        token_updater=persist,
    )
    return session


def client_config(path):
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    installed = config.get("installed", {})
    if installed.get("auth_uri") != "https://accounts.google.com/o/oauth2/auth":
        raise RuntimeError("Unexpected OAuth authorization endpoint")
    if installed.get("token_uri") != "https://oauth2.googleapis.com/token":
        raise RuntimeError("Unexpected OAuth token endpoint")
    return config


def login(args):
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_config(
        client_config(args.client_config), SCOPES, autogenerate_code_verifier=True
    )
    flow.redirect_uri = REDIRECT
    auth_url, _ = flow.authorization_url(prompt="consent", token_usage="remote")
    # A local form keeps the one-time authorization code out of chat and shell history.
    form_nonce = base64.urlsafe_b64encode(os.urandom(32)).decode()
    outcome = {"finished": False, "success": False}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *unused):
            pass

        def respond(self, body, status=200):
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; form-action 'self'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def do_GET(self):
            if self.path != "/" or self.headers.get("Host") != f"127.0.0.1:{args.port}":
                self.respond("Not found", 404)
                return
            self.respond(
                '<meta charset="utf-8"><title>KOL Colab connection</title>'
                "<h2>Kết nối Colab cho training</h2>"
                '<p>1. <a target="_blank" rel="noopener noreferrer" href="'
                + html.escape(auth_url, quote=True)
                + '">Đăng nhập và cấp quyền tại Google</a>.</p>'
                "<p>2. Google hiển thị mã xác thực. Dán mã vào đây, không gửi vào chat.</p>"
                "<p>Chỉ kiểm tra kết nối; không cấp phát GPU hoặc chạy training.</p>"
                '<form method="post" action="/finish"><input type="hidden" name="nonce" '
                f'value="{form_nonce}"><input name="code" autocomplete="off" '
                'required size="70"><button>Kết nối</button></form>'
            )

        def do_POST(self):
            if self.path != "/finish" or self.headers.get("Host") != f"127.0.0.1:{args.port}":
                self.respond("Invalid request", 400)
                return
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length < 16384:
                self.respond("Invalid request", 400)
                return
            form = parse_qs(self.rfile.read(length).decode())
            if form.get("nonce") != [form_nonce]:
                self.respond("Invalid form", 403)
                return
            code = form.get("code", [""])[0].strip()
            if code.startswith("https://"):
                code = parse_qs(urlparse(code).query).get("code", [""])[0]
            if not code:
                self.respond("Missing code", 400)
                return
            try:
                complete_login(flow, code, args.token)
            except LoginFailure as exc:
                diagnostic = {"state": "failed", "stage": exc.stage, "reason": exc.reason}
                diagnostic_path = args.token.parent / "login-status.json"
                diagnostic_path.write_text(json.dumps(diagnostic, indent=2), encoding="utf-8")
                print(json.dumps(diagnostic), flush=True)
                descriptions = {
                    "token_exchange": "Google chưa đổi được mã lấy token.",
                    "scope_validation": "Token nhận được chưa xác nhận đủ quyền Colab.",
                    "token_storage": "Đã đổi mã nhưng chưa lưu được token trên Windows.",
                }
                self.respond(
                    '<meta charset="utf-8"><h2>Kết nối chưa hoàn tất</h2><p>'
                    + descriptions[exc.stage]
                    + f" Mã lỗi: {exc.reason}.</p>"
                    + '<p><a href="/">Quay lại</a>, mở liên kết Google và lấy mã mới '
                    + "trong cùng lần chạy login này. Không dùng lại mã cũ.</p>",
                    400,
                )
                return
            (args.token.parent / "login-status.json").write_text(
                json.dumps({"state": "authorized"}), encoding="utf-8"
            )
            outcome.update(finished=True, success=True)
            self.respond("Đã lưu kết nối Colab an toàn trên máy. Bạn có thể đóng trang này.")

    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.timeout = 1
        print(f"Open http://127.0.0.1:{args.port}/ to sign in (expires in 15 minutes).", flush=True)
        deadline = time.monotonic() + 900
        while not outcome["finished"] and time.monotonic() < deadline:
            server.handle_request()
    if not outcome["success"]:
        raise RuntimeError("Sign-in timed out; run login again")
    print("Colab authorization saved; checking read-only API access.")


def api_get(session, resource):
    if resource not in {"subscription", "runtimes", "runtimespecs"}:
        raise ValueError("Only read-only connection probes are supported")
    response = session.get(BASE + resource, timeout=30, allow_redirects=False)
    if response.status_code != 200:
        # Never propagate provider bodies or connectionInfo (which contains runtime tokens).
        reason = None
        try:
            for item in response.json().get("error", {}).get("details", []):
                candidate = item.get("reason", "")
                if re.fullmatch(r"[A-Z_]{1,80}", candidate):
                    reason = candidate
                    break
        except (ValueError, AttributeError, TypeError):
            pass
        return {"ok": False, "http_status": response.status_code, "reason": reason}
    body = response.json()
    result = {"ok": True, "http_status": 200}
    if resource == "runtimes":
        result["runtime_names"] = [r.get("name") for r in body.get("runtimes", [])]
    elif resource == "runtimespecs":
        result["specs"] = [
            {"key": r.get("key"), "eligible": r.get("eligible")}
            for r in body.get("runtimeSpecs", [])
        ]
    else:
        result["response_fields"] = sorted(body)
    return result


def probe(args):
    with authorized_session(args.token) as session:
        if args.quota_project:
            session.headers["x-goog-user-project"] = args.quota_project
        results = {r: api_get(session, r) for r in ("subscription", "runtimes", "runtimespecs")}
    report = {"state": "connected" if all(r["ok"] for r in results.values()) else "blocked"}
    report["checks"] = results
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["state"] == "connected" else 2


def main():
    root = Path(__file__).resolve().parents[4]
    local = root / ".local" / "colab-control"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["login", "probe"])
    parser.add_argument("--client-config", type=Path, default=local / "oauth-client.json")
    parser.add_argument("--token", type=Path, default=local / "token.dpapi")
    parser.add_argument("--report", type=Path, default=local / "probe.json")
    parser.add_argument("--quota-project", help="Explicit Google Cloud quota project, if required")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    try:
        if args.command == "login":
            login(args)
        return probe(args)
    except Exception as exc:
        # Do not print exception messages: OAuth libraries can embed tokens/response bodies.
        print(f"Connection failed ({type(exc).__name__}); no credentials printed.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
