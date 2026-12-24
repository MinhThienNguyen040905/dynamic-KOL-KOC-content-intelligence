import hashlib
import json
import zipfile
from types import SimpleNamespace

import pytest

from kol.colab_training import (
    Colab,
    digest,
    inspect_bundle,
    inventory_code,
    restore_inventory,
    run_lock,
    safe_relative,
    sync,
    write,
)


@pytest.mark.parametrize("name", ["../token", "C:/token", "/etc/passwd", "a\\b", ""])
def test_artifact_path_rejects_escape(name):
    with pytest.raises(ValueError):
        safe_relative(name)


def test_training_bundle_requires_exact_members_and_hashes(tmp_path):
    archive = tmp_path / "bundle.zip"
    content = json.dumps(
        {"dataset_digest": "dataset", "labels": ["a"], "taxonomy_checksum": "tree"}
    ).encode()
    manifest = {
        "bundle_digest": "bundle",
        "files": {"dataset/manifest.json": hashlib.sha256(content).hexdigest()},
    }
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("dataset/manifest.json", content)
        z.writestr("bundle-manifest.json", json.dumps(manifest))
    assert inspect_bundle(archive, digest(archive))["dataset_digest"] == "dataset"
    with zipfile.ZipFile(archive, "a") as z:
        z.writestr(".env", "must not ship")
    with pytest.raises(ValueError, match="Unexpected"):
        inspect_bundle(archive, digest(archive))


def test_sync_commits_pointer_after_artifact_and_retains_objects(tmp_path):
    checksum = hashlib.sha256(b"checkpoint").hexdigest()
    pointer = json.dumps({"sha256": checksum}).encode()
    pointer_sha = hashlib.sha256(pointer).hexdigest()
    files = [
        {"name": "resume.json", "size": len(pointer), "sha256": pointer_sha},
        {"name": "resume-0.pt", "size": 10, "sha256": checksum},
    ]
    calls = []

    def download(remote, target, expected, size):
        calls.append(remote)
        target.write_bytes(pointer if expected == pointer_sha else b"checkpoint")

    fake = SimpleNamespace(
        execute=lambda code: {"files": files, "job": {"phase": "training"}}, download=download
    )
    assert sync(fake, "/content/kol-auto-test", tmp_path)["phase"] == "training"
    assert calls[0].endswith("resume-0.pt")
    assert json.loads((tmp_path / "artifacts/resume.json").read_text())["sha256"] == checksum
    assert (tmp_path / "objects" / checksum).read_bytes() == b"checkpoint"


def test_remote_snapshot_survives_concurrent_atomic_checkpoint_replacement(tmp_path, capsys):
    remote = tmp_path / "remote"
    source = remote / "persist/resume-0.pt"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"complete-epoch-one")
    exec(inventory_code(str(remote)), {})
    listing = json.loads(capsys.readouterr().out)
    frozen = __import__("pathlib").Path(listing["snapshot"]) / "resume-0.pt"
    replacement = source.with_suffix(".uploading")
    replacement.write_bytes(b"complete-epoch-three")
    replacement.replace(source)
    assert frozen.read_bytes() == b"complete-epoch-one"
    assert source.read_bytes() == b"complete-epoch-three"
    assert listing["files"][0]["sha256"] == digest(frozen)


def test_sync_downloads_from_owned_immutable_snapshot(tmp_path):
    checksum = hashlib.sha256(b"epoch-one").hexdigest()
    remote = "/content/kol-auto-test"
    frozen = remote + "/snapshots/" + "a" * 32
    calls = []

    def download(path, target, expected, size):
        calls.append(path)
        target.write_bytes(b"epoch-one")

    client = SimpleNamespace(
        execute=lambda code: {
            "job": {"phase": "training"},
            "snapshot": frozen,
            "files": [{"name": "resume-0.pt", "sha256": checksum, "size": 9}],
        },
        download=download,
    )
    sync(client, remote, tmp_path)
    assert calls == [frozen.lstrip("/") + "/resume-0.pt"]


def test_atomic_status_write_retries_transient_windows_reader_lock(tmp_path, monkeypatch):
    from pathlib import Path

    original = Path.replace
    calls = []

    def busy_then_replace(self, target):
        calls.append(target)
        if len(calls) == 1:
            raise PermissionError("synthetic temporary reader lock")
        return original(self, target)

    monkeypatch.setattr(Path, "replace", busy_then_replace)
    monkeypatch.setattr("kol.colab_training.time.sleep", lambda _: None)
    path = tmp_path / "state.json"
    write(path, {"state": "running"})
    assert json.loads(path.read_text()) == {"state": "running"} and len(calls) == 2


def test_restore_uses_committed_pointer_and_keeps_redundant_slot_local(tmp_path):
    objects = tmp_path / "objects"
    objects.mkdir()
    pointer = json.dumps({"file": "resume-0.pt", "sha256": "a" * 64, "epoch": 2}).encode()
    pointer_sha = hashlib.sha256(pointer).hexdigest()
    (objects / pointer_sha).write_bytes(pointer)
    files = [
        {"name": "resume-0.pt", "sha256": "a" * 64, "size": 100},
        {"name": "resume-1.pt", "sha256": "b" * 64, "size": 100},
        {"name": "resume.json", "sha256": pointer_sha, "size": len(pointer)},
        {"name": "best-epoch-00/encoder.safetensors", "sha256": "c" * 64, "size": 30},
    ]
    write(tmp_path / "inventory.json", files)
    selected = restore_inventory(tmp_path)
    assert {r["name"] for r in selected} == {
        "resume-0.pt",
        "resume.json",
        "best-epoch-00/encoder.safetensors",
    }
    assert json.loads((tmp_path / "inventory.json").read_text()) == files
    (objects / pointer_sha).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="pointer checksum"):
        restore_inventory(tmp_path)


def test_download_checksum_failure_preserves_previous_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr("kol.colab_training.time.sleep", lambda seconds: None)
    target = tmp_path / "weights.bin"
    target.write_bytes(b"old")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *unused):
            pass

        def iter_content(self, size):
            yield b"bad"

    fake = SimpleNamespace(transfer=lambda *args, **kwargs: Response())
    with pytest.raises(ValueError, match="checksum"):
        Colab.download(fake, "content/kol-auto-test/weights", target, "0" * 64, 3)
    assert target.read_bytes() == b"old"


def test_interrupted_download_resumes_at_verified_range(tmp_path, monkeypatch):
    from requests.exceptions import ConnectionError

    monkeypatch.setattr("kol.colab_training.time.sleep", lambda seconds: None)
    calls = []

    class Response:
        def __init__(self, resumed):
            self.status_code = 206 if resumed else 200
            self.headers = {"Content-Range": "bytes 3-5/6"} if resumed else {}
            self.resumed = resumed

        def __enter__(self):
            return self

        def __exit__(self, *unused):
            pass

        def iter_content(self, chunk):
            if self.resumed:
                yield b"def"
            else:
                yield b"abc"
                raise ConnectionError("synthetic disconnect")

    def transfer(method, remote, **kwargs):
        calls.append(kwargs["headers"])
        return Response(len(calls) == 2)

    fake = SimpleNamespace(transfer=transfer)
    target = tmp_path / "result"
    Colab.download(
        fake, "content/kol-auto-test/result", target, hashlib.sha256(b"abcdef").hexdigest(), 6
    )
    assert target.read_bytes() == b"abcdef"
    assert calls == [{}, {"Range": "bytes=3-"}]


def test_upload_resumes_only_checksum_matching_independent_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr("kol.colab_training.CHUNK", 3)
    source = tmp_path / "source"
    source.write_bytes(b"abcdef")
    remote = "content/kol-auto-test/bundle.zip"
    execution_calls = []
    transfers = []

    def execute(code):
        execution_calls.append(code)
        if "actual==expected" in code:
            return {"verified": True}
        return {"parts": {"00000": hashlib.sha256(b"abc").hexdigest()}}

    def upload_parts(blocks):
        transfers.extend(path for path, _ in blocks)

    fake = SimpleNamespace(execute=execute, upload_parts=upload_parts)
    Colab.upload(fake, source, remote)
    assert transfers == [remote + ".part-00001"]
    assert len(execution_calls) == 3


def test_upload_checks_chunks_before_large_file_assembly(tmp_path, monkeypatch):
    import ast

    monkeypatch.setattr("kol.colab_training.CHUNK", 2)
    monkeypatch.setattr("kol.colab_training.VERIFY_PARTS", 4)
    source = tmp_path / "source"
    source.write_bytes(b"abcdefghij")
    received, batches = {}, []

    def execute(code):
        if "actual==expected" in code:
            assignment = next(n for n in ast.parse(code).body if isinstance(n, ast.Assign))
            expected = json.loads(assignment.value.args[0].value)
            batches.append(len(expected))
            return {
                "verified": all(
                    hashlib.sha256(received[n]).hexdigest() == h for n, h in expected.items()
                )
            }
        if "os.replace" in code:
            assert batches == [4, 1]
        return {}

    def upload_parts(blocks):
        received.update({"/" + path: block for path, block in blocks})

    fake = SimpleNamespace(execute=execute, upload_parts=upload_parts)
    Colab.upload(fake, source, "content/kol-auto-test/big")
    assert batches == [4, 1]

    received.clear()
    fake.execute = lambda code: {"verified": False} if "actual==expected" in code else {}
    with pytest.raises(ValueError, match="chunk checksum"):
        Colab.upload(fake, source, "content/kol-auto-test/big")


@pytest.mark.parametrize(
    ("responses", "expected"),
    [
        ([{"runtimeSpecs": []}], "runtime_not_eligible"),
        ([{"done": False}], "runtime_creation_invalid_operation"),
        ([{"done": True, "error": {"message": "sensitive detail"}}], "runtime_creation_rejected"),
    ],
)
def test_runtime_creation_reports_allowlisted_reason(responses, expected):
    from kol.colab_training import GPU_SPEC, network_error_code

    if "runtimeSpecs" not in responses[0]:
        responses = [{"runtimeSpecs": [{"key": GPU_SPEC, "eligible": True}]}, *responses]
    results = iter(responses)
    fake = SimpleNamespace(owned="runtimes/test", api=lambda *args, **kwargs: next(results))
    with pytest.raises(RuntimeError) as error:
        Colab.create(fake, GPU_SPEC, "request-id")
    assert network_error_code(error.value) == expected
    assert network_error_code(RuntimeError("sensitive detail")) == "controller_error"


def test_runtime_creation_rejection_keeps_only_safe_operation_status():
    from kol.colab_training import GPU_SPEC, ColabCreationError, network_error_code

    results = iter(
        [
            {"runtimeSpecs": [{"key": GPU_SPEC, "eligible": True}]},
            {
                "done": True,
                "error": {
                    "code": 9,
                    "message": "private provider detail",
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                            "reason": "QUOTA_EXCEEDED_USAGE_TIME",
                            "metadata": {"private": "token"},
                        }
                    ],
                },
            },
        ]
    )
    fake = SimpleNamespace(owned="runtimes/test", api=lambda *args, **kwargs: next(results))
    with pytest.raises(ColabCreationError) as error:
        Colab.create(fake, GPU_SPEC, "request-id")
    assert error.value.operation_status_code == 9
    assert error.value.operation_reason == "QUOTA_EXCEEDED_USAGE_TIME"
    assert network_error_code(error.value) == "runtime_creation_rejected"
    assert "private" not in str(error.value)
    assert ColabCreationError({"code": "secret"}).operation_status_code is None


@pytest.mark.parametrize(("status", "exists"), [(200, True), (404, False), (503, None)])
def test_runtime_lookup_distinguishes_absence_from_api_failure(status, exists):
    from kol.colab_training import ColabHTTPError, network_error_code

    fake = SimpleNamespace(
        owned="runtimes/test",
        _api_request=lambda *args, **kwargs: SimpleNamespace(status_code=status),
    )
    if exists is None:
        with pytest.raises(ColabHTTPError) as error:
            Colab.exists(fake)
        assert network_error_code(error.value) == "api_http_503"
    else:
        assert Colab.exists(fake) is exists


def test_tls_eof_can_retry_without_relaxing_certificate_checks(monkeypatch):
    import ssl

    import requests

    from kol.colab_training import network_error_code

    eof = requests.exceptions.SSLError(ssl.SSLEOFError(8, "EOF occurred in violation of protocol"))
    cert = requests.exceptions.SSLError(
        ssl.SSLCertVerificationError(1, "certificate verify failed")
    )
    assert network_error_code(eof) == "tls_eof"
    assert network_error_code(cert) == "tls_certificate"
    assert network_error_code(requests.exceptions.SSLError("unknown")) == "tls_error"
    monkeypatch.setattr("kol.colab_training.time.sleep", lambda _: None)
    calls = []

    def once(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise eof
        return "ok"

    fake = SimpleNamespace(_transfer_once=once, proxy=requests.Session(), proxy_info=None)
    assert Colab.transfer(fake, "PUT", "content/kol-auto-test/part") == "ok"
    fake.proxy.close()
    calls.clear()
    fake._transfer_once = lambda *a, **k: (_ for _ in ()).throw(cert)
    with pytest.raises(requests.exceptions.SSLError):
        Colab.transfer(fake, "PUT", "content/kol-auto-test/part")


def test_parallel_upload_uses_independent_sessions_and_sends_every_part(monkeypatch):
    import base64
    import threading
    from contextlib import nullcontext

    import requests

    barrier = threading.Barrier(4)
    sessions, received = [], {}

    class Session:
        def __enter__(self):
            sessions.append(self)
            return self

        def __exit__(self, *unused):
            pass

    def put(proxy, info, method, path, **kwargs):
        barrier.wait(timeout=5)
        received[path] = base64.b64decode(kwargs["json"]["content"])
        return nullcontext()

    monkeypatch.setattr(requests, "Session", Session)
    fake = SimpleNamespace(connection_info=lambda: {}, proxy_request=put)
    blocks = [(f"content/kol-auto-test/part-{i}", bytes([i])) for i in range(4)]
    Colab.upload_parts(fake, blocks)
    assert len(sessions) == 4 and len(set(sessions)) == 4
    assert received == dict(blocks)


@pytest.mark.parametrize("certificate", [False, True])
def test_parallel_tls_failure_uses_verified_serial_put_only_for_generic_tls(
    monkeypatch, certificate
):
    import ssl
    import threading
    from contextlib import nullcontext

    import requests

    serial = []
    main_thread = threading.get_ident()
    error = requests.exceptions.SSLError(
        ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED") if certificate else "unknown"
    )

    def put(proxy, info, method, path, **kwargs):
        if threading.get_ident() != main_thread:
            raise error
        serial.append(path)
        return nullcontext()

    monkeypatch.setattr(requests, "Session", lambda: nullcontext(object()))
    fake = SimpleNamespace(connection_info=lambda: {}, proxy_request=put)
    blocks = [(f"content/kol-auto-test/{i}", b"x") for i in range(4)]
    if certificate:
        with pytest.raises(requests.exceptions.SSLError):
            Colab.upload_parts(fake, blocks)
        assert not serial
    else:
        Colab.upload_parts(fake, blocks)
        assert fake.upload_parallelism == 1
        assert serial == [p for p, _ in blocks]


@pytest.mark.parametrize("certificate", [False, True])
def test_serial_tls_retry_refreshes_proxy_but_never_retries_certificate_error(
    monkeypatch, certificate
):
    import ssl
    from contextlib import nullcontext

    import requests

    calls, refresh = [], []
    error = requests.exceptions.SSLError(
        ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED") if certificate else "unknown"
    )

    def info():
        refresh.append(len(refresh))
        return {"version": refresh[-1]}

    def put(proxy, connection, method, path, **kwargs):
        calls.append(connection["version"])
        if len(calls) == 1:
            raise error
        return nullcontext()

    monkeypatch.setattr(requests, "Session", lambda: nullcontext(object()))
    monkeypatch.setattr("kol.colab_training.time.sleep", lambda _: None)
    fake = SimpleNamespace(connection_info=info, proxy_request=put, upload_parallelism=1)
    if certificate:
        with pytest.raises(requests.exceptions.SSLError):
            Colab.upload_parts(fake, [("content/kol-auto-test/part", b"x")])
        assert calls == [0]
    else:
        Colab.upload_parts(fake, [("content/kol-auto-test/part", b"x")])
        assert calls == [0, 1]


def test_mcp_rate_limit_retries_same_execution_after_server_delay(monkeypatch):
    calls, sleeps = [], []
    monkeypatch.setattr("kol.colab_training.time.sleep", sleeps.append)

    def post(url, **kwargs):
        calls.append(kwargs["json"])
        if len(calls) == 1:
            return SimpleNamespace(
                status_code=429, headers={"Retry-After": "75"}, close=lambda: None
            )
        return SimpleNamespace(
            status_code=200,
            text=json.dumps({"result": {"structuredContent": {"stdout": '{"ok": true}'}}}),
        )

    fake = SimpleNamespace(owned="runtimes/synthetic", session=SimpleNamespace(post=post))
    assert Colab.execute(fake, "print('synthetic')") == {"ok": True}
    assert calls[0] == calls[1] and sum(sleeps) == 75


@pytest.mark.parametrize("fraction", ["", ".616", ".616970", ".616970148"])
def test_proxy_expiry_accepts_colab_timestamp_precision(monkeypatch, fraction):
    import time

    calls = []
    info = {"expireTime": f"2000-01-01T00:00:00{fraction}Z"}
    fresh = {"url": "https://synthetic.googleusercontent.com/", "token": "synthetic"}
    response = SimpleNamespace(status_code=200)

    def api(*args):
        calls.append(1)
        return {"connectionInfo": fresh}

    fake = SimpleNamespace(
        proxy_info=(time.time(), info),
        api=api,
        owned="synthetic",
        proxy=SimpleNamespace(request=lambda *a, **k: response),
    )
    assert Colab._transfer_once(fake, "PUT", "content/kol-auto-test/part") is response
    assert len(calls) == 1 and fake.proxy_info[1] == fresh


def test_sync_failure_does_not_commit_new_resume_pointer(tmp_path):
    old = [{"name": "resume-0.pt", "sha256": "a" * 64, "size": 3}]
    (tmp_path / "inventory.json").write_text(json.dumps(old))
    objects = tmp_path / "objects"
    objects.mkdir()
    (objects / ("a" * 64)).write_bytes(b"old")
    files = [{"name": "resume-0.pt", "sha256": "b" * 64, "size": 3}]

    def fail(*unused):
        raise ValueError("checksum mismatch")

    fake = SimpleNamespace(execute=lambda code: {"job": {}, "files": files}, download=fail)
    with pytest.raises(ValueError):
        sync(fake, "/content/kol-auto-test", tmp_path)
    assert json.loads((tmp_path / "inventory.json").read_text()) == old
    assert (objects / ("a" * 64)).read_bytes() == b"old"


def test_only_one_controller_can_hold_a_run_and_lock_is_released(tmp_path):
    with run_lock(tmp_path):
        with pytest.raises(OSError):
            with run_lock(tmp_path):
                pytest.fail("second controller acquired active run")
    with run_lock(tmp_path):
        pass


def test_transfer_discards_stale_proxy_after_network_error(monkeypatch):
    import requests

    monkeypatch.setattr("kol.colab_training.time.sleep", lambda _: None)
    session = SimpleNamespace(close=lambda: None)
    monkeypatch.setattr(requests, "Session", lambda: session)
    calls = []
    fake = SimpleNamespace(proxy=session, proxy_info=(0, {"token": "synthetic-stale"}))

    def transfer_once(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise requests.exceptions.ConnectTimeout("synthetic network transition")
        assert fake.proxy_info is None
        return "success"

    fake._transfer_once = transfer_once
    assert Colab.transfer(fake, "PUT", "content/kol-auto-test/part") == "success"
    assert len(calls) == 2


def test_api_network_retry_requires_idempotency_and_preserves_tls(monkeypatch):
    import requests

    monkeypatch.setattr("kol.colab_training.time.sleep", lambda _: None)
    calls = []

    def request(*args, **kwargs):
        calls.append(1)
        assert kwargs.get("verify") is not False
        if len(calls) == 1:
            raise requests.exceptions.ConnectTimeout("synthetic")
        return "success"

    fake = SimpleNamespace(session=SimpleNamespace(request=request))
    assert Colab._api_request(fake, "GET", "https://colaboratory.googleapis.com/") == "success"
    calls.clear()
    with pytest.raises(requests.exceptions.ConnectTimeout):
        Colab._api_request(fake, "POST", "https://colaboratory.googleapis.com/")
    assert len(calls) == 1


def test_controller_reconnects_same_run_without_resetting_deadline(tmp_path, monkeypatch):
    from kol import colab_training as module

    calls = []
    monkeypatch.setattr(module.time, "sleep", lambda _: None)

    def attempt(args):
        calls.append(1)
        if len(calls) == 1:
            write(
                tmp_path / "run.json",
                {
                    "state": "needs_attention",
                    "error_type": "ConnectTimeout",
                    "started_at": module.time.time(),
                    "max_hours": 1,
                    "attempts": ["existing-runtime"],
                },
            )
            return 1
        prior = json.loads((tmp_path / "run.json").read_text())
        assert prior["attempts"] == ["existing-runtime"]
        assert prior["network_reconnects"] == 1 and args._network_reconnect
        return 0

    monkeypatch.setattr(module, "_controller", attempt)
    assert module.controller(SimpleNamespace(output=tmp_path, command="run")) == 0
    assert len(calls) == 2


def test_expired_reconnect_honors_stop_and_never_allocates_runtime(tmp_path, monkeypatch):
    from kol import colab_training as module

    bundle = tmp_path / "bundle"
    bundle.write_bytes(b"synthetic")
    write(
        tmp_path / "run.json",
        {
            "state": "needs_attention",
            "bundle_sha256": digest(bundle),
            "epochs": 1,
            "transfer_test": True,
            "started_at": 0,
            "max_hours": 1,
            "attempts": [{"runtime": "runtimes/kol-train-" + "a" * 16}],
        },
    )
    (tmp_path / "stop.request").touch()
    control = tmp_path / "control"
    write(control / "config.json", {"quota_project": "synthetic"})
    monkeypatch.setattr(module, "CONTROL", control)
    monkeypatch.setattr(
        module, "Colab", lambda *args: SimpleNamespace(exists=lambda: False, close=lambda: None)
    )
    args = SimpleNamespace(
        output=tmp_path,
        bundle=bundle,
        epochs=1,
        transfer_test=True,
        command="run",
        _network_reconnect=True,
    )
    assert module._controller(args) == 1
    assert (tmp_path / "stop.request").exists()
    assert json.loads((tmp_path / "run.json").read_text())["cleanup_confirmed"]
