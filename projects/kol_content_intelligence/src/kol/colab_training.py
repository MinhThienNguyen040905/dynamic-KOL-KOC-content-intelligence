"""Standalone, resumable Colab training controller; independent of the product stack."""

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import ssl
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlparse

from kol.colab_control import authorized_session
from kol.colab_smoke import API, CPU_SPEC, decode_mcp, decode_transport

GPU_SPEC = {"variant": "VARIANT_GPU", "accelerator": "T4", "shape": "SHAPE_STANDARD"}
CHUNK = 4 * 1024 * 1024
VERIFY_PARTS = 16
ROOT = Path(__file__).resolve().parents[4]
CONTROL = ROOT / ".local/colab-control"


class ColabHTTPError(RuntimeError):
    def __init__(self, operation, status):
        self.code = f"{operation}_http_{status}"
        self.transient = status in {408, 429, 500, 502, 503, 504}
        super().__init__(self.code)


class ColabCreationError(RuntimeError):
    def __init__(self, error):
        code = error.get("code") if isinstance(error, dict) else None
        self.operation_status_code = code if type(code) is int and 1 <= code <= 16 else None
        self.operation_reason = None
        if isinstance(error, dict):
            for detail in error.get("details") or []:
                if (
                    isinstance(detail, dict)
                    and detail.get("@type") == "type.googleapis.com/google.rpc.ErrorInfo"
                    and detail.get("reason") == "QUOTA_EXCEEDED_USAGE_TIME"
                ):
                    self.operation_reason = "QUOTA_EXCEEDED_USAGE_TIME"
                    break
        super().__init__("Runtime creation rejected")


def network_error_code(exc):
    """Allowlisted diagnostics only; exception text can contain proxy credentials."""
    import requests

    if isinstance(exc, ColabHTTPError):
        return exc.code
    if isinstance(exc, ColabCreationError):
        return "runtime_creation_rejected"
    if type(exc) is RuntimeError:
        creation_code = {
            "Requested runtime is not eligible": "runtime_not_eligible",
            "Invalid creation operation": "runtime_creation_invalid_operation",
            "Runtime creation rejected": "runtime_creation_rejected",
        }.get(str(exc))
        if creation_code:
            return creation_code
    if isinstance(exc, requests.exceptions.SSLError):
        seen, pending = set(), [exc]
        while pending:
            item = pending.pop()
            if id(item) in seen:
                continue
            seen.add(id(item))
            if isinstance(item, ssl.SSLCertVerificationError):
                return "tls_certificate"
            pending.extend(
                value
                for value in (
                    getattr(item, "reason", None),
                    getattr(item, "__cause__", None),
                    getattr(item, "__context__", None),
                    *getattr(item, "args", ()),
                )
                if isinstance(value, BaseException)
            )
        message = str(exc).upper()
        if "CERTIFICATE_VERIFY_FAILED" in message or "HOSTNAME MISMATCH" in message:
            return "tls_certificate"
        if "EOF OCCURRED" in message or "UNEXPECTED_EOF" in message:
            return "tls_eof"
        return "tls_error"
    return (
        "network_interrupted"
        if isinstance(exc, requests.exceptions.RequestException)
        else "controller_error"
    )


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            value.update(block)
    return value.hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".writing")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    for attempt in range(5):
        try:
            temporary.replace(path)
            break
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1 * (attempt + 1))


def safe_relative(name):
    path = Path(name)
    if (
        not name
        or name.startswith("/")
        or not path.parts
        or "\\" in name
        or path.is_absolute()
        or ".." in path.parts
        or ":" in name
    ):
        raise ValueError("Unsafe artifact path")
    return path


def inspect_bundle(path, expected):
    if digest(path) != expected:
        raise ValueError("Bundle archive checksum mismatch")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive names")
        manifest = json.loads(archive.read("bundle-manifest.json"))
        if set(names) != set(manifest["files"]) | {"bundle-manifest.json"}:
            raise ValueError("Unexpected bundle files")
        for info in archive.infolist():
            safe_relative(info.filename)
            if info.filename == "bundle-manifest.json":
                continue
            if info.filename != "experiment.json" and not (
                info.filename.startswith(("base-model/", "checkpoint/", "dataset/", "source/kol/"))
            ):
                raise ValueError("Bundle outside allowlist")
            h = hashlib.sha256()
            with archive.open(info) as stream:
                for block in iter(lambda: stream.read(CHUNK), b""):
                    h.update(block)
            if h.hexdigest() != manifest["files"][info.filename]:
                raise ValueError("Bundle member checksum mismatch")
        dataset = json.loads(archive.read("dataset/manifest.json"))
    return {
        "bundle_digest": manifest["bundle_digest"],
        "dataset_digest": dataset["dataset_digest"],
        "labels": dataset["labels"],
        "taxonomy_checksum": dataset["taxonomy_checksum"],
    }


class Colab:
    def __init__(self, project, owned):
        import requests

        if not re.fullmatch(r"runtimes/kol-train-[a-f0-9]{16}", owned):
            raise ValueError("Invalid owned runtime")
        self.owned = owned
        self.session = authorized_session(CONTROL / "token.dpapi")
        self.session.headers["x-goog-user-project"] = project
        self.proxy = requests.Session()
        self.proxy_info = None

    def api(self, method, path, **kwargs):
        response = self._api_request(
            method, API + path, timeout=45, allow_redirects=False, **kwargs
        )
        if response.status_code not in {200, 201, 204}:
            raise ColabHTTPError("api", response.status_code)
        return response.json() if response.content else {}

    def _api_request(self, method, url, **kwargs):
        import requests

        retry_safe = method in {"GET", "DELETE"} or bool(kwargs.get("params", {}).get("requestId"))
        for attempt in range(4 if retry_safe else 1):
            try:
                return self.session.request(method, url, **kwargs)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                if isinstance(exc, requests.exceptions.SSLError) or not retry_safe or attempt == 3:
                    raise
                time.sleep(min(2 ** (attempt + 1), 15))

    def exists(self):
        response = self._api_request(
            "GET", API + "v1beta/" + self.owned, timeout=30, allow_redirects=False
        )
        if response.status_code == 404:
            return False
        if response.status_code != 200:
            raise ColabHTTPError("api", response.status_code)
        return True

    def create(self, spec, request_id):
        specs = self.api("GET", "v1beta/runtimespecs")
        if not any(
            r.get("eligible") and r.get("key") == spec for r in specs.get("runtimeSpecs", [])
        ):
            raise RuntimeError("Requested runtime is not eligible")
        operation = self.api(
            "POST",
            "v1beta/runtimes",
            params={"runtimeId": self.owned.split("/")[1], "requestId": request_id},
            json={"runtimeSpec": spec},
        )
        deadline = time.monotonic() + 300
        while not operation.get("done"):
            name = operation.get("name", "")
            if not re.fullmatch(r"operations/[A-Za-z0-9_./-]+", name):
                raise RuntimeError("Invalid creation operation")
            if time.monotonic() > deadline:
                raise TimeoutError("Runtime creation timed out")
            time.sleep(3)
            operation = self.api("GET", "v1/" + name)
        if operation.get("error"):
            raise ColabCreationError(operation["error"])

    def execute(self, code):
        body = {
            "session": self.owned + "/sessions/controller",
            "executionId": str(uuid.uuid4()),
            "code": code,
        }
        request = {
            "jsonrpc": "2.0",
            "id": uuid.uuid4().hex,
            "method": "tools/call",
            "params": {"name": "execute_code", "arguments": body},
        }
        # A rejected rate-limited call has not executed. Keep its execution ID
        # and back off in place instead of re-running all the preceding stages.
        for attempt in range(4):
            response = self.session.post(
                API + "mcp",
                json=request,
                headers={"Accept": "application/json, text/event-stream"},
                timeout=90,
                allow_redirects=False,
            )
            if response.status_code != 429 or attempt == 3:
                break
            retry_after = response.headers.get("Retry-After", "")
            delay = max(60 * (attempt + 1), int(retry_after) if retry_after.isdigit() else 0)
            response.close()
            deadline = getattr(self, "deadline", time.time() + 600)
            if delay >= deadline - time.time():
                raise ColabHTTPError("mcp", 429)
            print(json.dumps({"phase": "colab_rate_limit_wait", "wait_seconds": delay}), flush=True)
            for _ in range(delay):
                if getattr(self, "stop_file", None) and self.stop_file.exists():
                    raise KeyboardInterrupt
                if time.time() >= deadline:
                    raise TimeoutError("Training wall-clock budget exhausted")
                time.sleep(1)
        if response.status_code != 200:
            raise ColabHTTPError("mcp", response.status_code)
        result = decode_mcp(decode_transport(response.text))
        if result.get("executionError") or result.get("outputTruncated"):
            raise RuntimeError("Remote control code failed")
        return json.loads(result.get("stdout", "{}"))

    def close(self):
        self.proxy.close()
        self.session.close()

    def connection_info(self):
        expired = False
        if self.proxy_info and self.proxy_info[1].get("expireTime"):
            expired = (
                datetime.fromisoformat(
                    re.sub(
                        r"(\.\d{6})\d+(?=Z|[+-])", r"\1", self.proxy_info[1]["expireTime"]
                    ).replace("Z", "+00:00")
                ).timestamp()
                <= time.time() + 120
            )
        if self.proxy_info is None or expired or time.time() - self.proxy_info[0] > 1200:
            info = self.api("GET", "v1beta/" + self.owned)["connectionInfo"]
            parsed = urlparse(info["url"])
            if (
                parsed.scheme != "https"
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("Invalid Colab proxy URL")
            if not parsed.hostname or not parsed.hostname.endswith(
                (".googleusercontent.com", ".google.com", ".r.colab.dev")
            ):
                raise ValueError("Unexpected Colab proxy host")
            self.proxy_info = (time.time(), info)
        return self.proxy_info[1]

    @staticmethod
    def proxy_request(proxy, info, method, path, **kwargs):
        if not path.startswith("content/kol-auto-") or ".." in path.split("/"):
            raise ValueError("Unexpected remote transfer path")
        section = "api/contents/" if method == "PUT" else "files/"
        extra_headers = kwargs.pop("headers", {})
        response = proxy.request(
            method,
            info["url"].rstrip("/") + "/" + section + quote(path, safe="/"),
            headers={**extra_headers, "X-Colab-Runtime-Proxy-Token": info["token"]},
            timeout=(15, 120),
            allow_redirects=False,
            **kwargs,
        )
        if response.status_code not in {200, 201, 206}:
            response.close()
            raise ColabHTTPError("proxy", response.status_code)
        return response

    def _transfer_once(self, method, path, **kwargs):
        return Colab.proxy_request(self.proxy, Colab.connection_info(self), method, path, **kwargs)

    def transfer(self, method, path, **kwargs):
        import requests

        for attempt in range(3):
            try:
                return self._transfer_once(method, path, **kwargs)
            except (requests.exceptions.RequestException, ColabHTTPError) as exc:
                if isinstance(exc, ColabHTTPError) and not exc.transient:
                    raise
                if attempt == 2 or network_error_code(exc) in {"tls_certificate", "tls_error"}:
                    raise
                self.proxy_info = None
                self.proxy.close()
                self.proxy = requests.Session()
                time.sleep(2 ** (attempt + 1))

    def upload_parts(self, blocks):
        """Bound parallelism to four independent PUTs, each with its own HTTP session."""
        import requests

        info = self.connection_info()

        def put(item, serial=False):
            nonlocal info
            path, block = item
            payload = {
                "type": "file",
                "format": "base64",
                "content": base64.b64encode(block).decode(),
            }
            for attempt in range(3):
                try:
                    with requests.Session() as proxy:
                        with self.proxy_request(proxy, info, "PUT", path, json=payload):
                            return
                except (requests.exceptions.RequestException, ColabHTTPError) as exc:
                    code = network_error_code(exc)
                    if (
                        attempt == 2
                        or (isinstance(exc, ColabHTTPError) and not exc.transient)
                        or code == "tls_certificate"
                        or (code == "tls_error" and not serial)
                    ):
                        raise
                    if serial:
                        if time.time() >= getattr(self, "deadline", float("inf")):
                            raise TimeoutError("Training wall-clock budget exhausted")
                        if getattr(self, "stop_file", None) and self.stop_file.exists():
                            raise KeyboardInterrupt
                        # Refresh the signed proxy connection, then retry the same immutable
                        # chunk with normal HTTPS verification. Never bypass certificate checks.
                        self.proxy_info = None
                        info = self.connection_info()
                    time.sleep(2 ** (attempt + 1))

        parallelism = getattr(self, "upload_parallelism", 4)
        if parallelism == 1:
            for block in blocks:
                put(block, serial=True)
            return
        try:
            with ThreadPoolExecutor(max_workers=parallelism) as executor:
                list(executor.map(put, blocks))
        except requests.exceptions.SSLError as exc:
            if network_error_code(exc) != "tls_error":
                raise
            # A fresh verified HTTPS connection may work without parallel PUTs.
            # Identical chunk paths and the subsequent remote checksum make this safe.
            self.upload_parallelism = 1
            print(json.dumps({"phase": "upload_serial_fallback"}), flush=True)
            for block in blocks:
                put(block, serial=True)

    def upload(self, source, remote, progress=None):
        """Independent chunk files avoid ambiguous append retries corrupting large uploads."""
        source_digest = digest(source)
        existing = self.execute(
            "import json,hashlib\nfrom pathlib import Path\np=Path(" + repr("/" + remote) + ")\n"
            "def _upload_sha(f):\n h=hashlib.sha256()\n with f.open('rb') as s:\n"
            "  while b:=s.read(4194304): h.update(b)\n return h.hexdigest()\n"
            "print(json.dumps({'complete':p.exists() and _upload_sha(p)=="
            + repr(source_digest)
            + ","
            "'parts':{f.name.rsplit('.part-',1)[-1]:_upload_sha(f) for f in p.parent.glob(p.name+'.part-*')}}))"
        )
        if existing.get("complete"):
            if progress:
                progress(source.stat().st_size)
            return
        parts, pending, blocks = [], {}, []

        def verify_parts():
            if not pending:
                return
            for offset in range(0, len(blocks), 4):
                self.upload_parts(blocks[offset : offset + 4])
            result = self.execute(
                "import json,hashlib\nfrom pathlib import Path\nexpected=json.loads("
                + repr(json.dumps(pending))
                + ")\nactual={name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in expected}\n"
                "print(json.dumps({'verified':actual==expected}))"
            )
            if result.get("verified") is not True:
                raise ValueError("Uploaded chunk checksum mismatch")
            pending.clear()
            blocks.clear()

        with source.open("rb") as stream:
            for number, block in enumerate(iter(lambda: stream.read(CHUNK), b"")):
                part = remote + f".part-{number:05}"
                if (
                    existing.get("parts", {}).get(f"{number:05}")
                    != hashlib.sha256(block).hexdigest()
                ):
                    blocks.append((part, block))
                    pending["/" + part] = hashlib.sha256(block).hexdigest()
                parts.append("/" + part)
                # Validate actual incoming data in the kernel during long transfers, rather
                # than leave a multi-GB restore unchecked until the final assembly.
                if len(pending) >= VERIFY_PARTS:
                    verify_parts()
                if progress and not pending:
                    progress(min((number + 1) * CHUNK, source.stat().st_size))
        verify_parts()
        if progress:
            progress(source.stat().st_size)
        payload = json.dumps({"parts": parts, "target": "/" + remote, "sha": source_digest})
        self.execute(
            "import json,hashlib,os\nfrom pathlib import Path\np=json.loads("
            + repr(payload)
            + ")\n"
            "tmp=Path(p['target']+'.uploading')\nh=hashlib.sha256()\nwith tmp.open('wb') as out:\n"
            " for name in p['parts']:\n  with open(name,'rb') as src:\n"
            "   while block:=src.read(4194304): out.write(block);h.update(block)\n"
            "assert h.hexdigest()==p['sha'],'upload checksum'\nos.replace(tmp,p['target'])\n"
            "for name in p['parts']: os.unlink(name)\nprint(json.dumps({'verified':True}))"
        )

    def download(self, remote, target, expected, size):
        if target.exists() and target.stat().st_size == size and digest(target) == expected:
            return
        if shutil.disk_usage(target.parent).free < size + 2 * 1024**3:
            raise RuntimeError("Insufficient local artifact storage")
        temporary = target.with_name(target.name + ".downloading")
        for attempt in range(3):
            offset = temporary.stat().st_size if temporary.exists() else 0
            if offset == size and digest(temporary) == expected:
                temporary.replace(target)
                return
            try:
                headers = {"Range": f"bytes={offset}-"} if 0 < offset < size else {}
                with self.transfer("GET", remote, stream=True, headers=headers) as response:
                    resumed = offset and getattr(response, "status_code", 200) == 206
                    if resumed and not response.headers.get("Content-Range", "").startswith(
                        f"bytes {offset}-"
                    ):
                        raise ValueError("Invalid download range")
                    total = offset if resumed else 0
                    with temporary.open("ab" if resumed else "wb") as stream:
                        for block in response.iter_content(CHUNK):
                            total += len(block)
                            if total > size:
                                raise ValueError("Artifact exceeds declared size")
                            stream.write(block)
                if total != size or digest(temporary) != expected:
                    temporary.unlink(missing_ok=True)
                    raise ValueError("Downloaded artifact checksum mismatch")
                temporary.replace(target)
                return
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2 ** (attempt + 1))

    def delete_owned(self):
        response = self._api_request(
            "DELETE", API + "v1beta/" + self.owned, timeout=45, allow_redirects=False
        )
        if response.status_code not in {200, 204, 404} or self.exists():
            raise RuntimeError("Runtime cleanup unconfirmed")


def inventory_code(remote):
    return """import json,hashlib,os,uuid,shutil,re
from pathlib import Path
r=Path(REMOTE)
job=json.loads((r/'job-state.json').read_text()) if (r/'job-state.json').exists() else {'phase':'not_started'}
if job['phase'] not in ('finished','failed') and (r/'launch.json').exists():
 try: os.kill(json.loads((r/'launch.json').read_text())['pid'],0)
 except ProcessLookupError: job={'phase':'failed','error_type':'WorkerDisappeared'}
files=[]
cache=globals().setdefault('_kol_file_hashes',{})
snapshots=r/'snapshots'
snapshots.mkdir(exist_ok=True)
snapshot=snapshots/uuid.uuid4().hex
snapshot.mkdir()
for p in (r/'persist').rglob('*'):
 if p.is_file() and not p.name.endswith(('.writing','.uploading')):
  target=snapshot/p.relative_to(r/'persist')
  target.parent.mkdir(parents=True,exist_ok=True)
  try: os.link(p,target)
  except FileNotFoundError: continue
  stat=target.stat(); key=(stat.st_ino,stat.st_mtime_ns,stat.st_size)
  if key not in cache:
   h=hashlib.sha256()
   with target.open('rb') as f:
    while b:=f.read(4194304): h.update(b)
   cache[key]=h.hexdigest()
  files.append({'name':str(p.relative_to(r/'persist')),'size':stat.st_size,'sha256':cache[key]})
older=sorted((p for p in snapshots.iterdir() if p.is_dir() and re.fullmatch('[a-f0-9]{32}',p.name)),key=lambda p:p.stat().st_mtime,reverse=True)
for p in older[3:]:
 assert p.resolve().is_relative_to(snapshots.resolve()) and not p.is_symlink()
 shutil.rmtree(p)
print(json.dumps({'job':job,'files':files,'snapshot':str(snapshot)}))
""".replace("REMOTE", repr(remote))


def sync(client, remote, output):
    listing = client.execute(inventory_code(remote))
    files = listing["files"]
    snapshot = listing.get("snapshot", remote + "/persist")
    if snapshot != remote + "/persist" and not re.fullmatch(
        re.escape(remote) + r"/snapshots/[a-f0-9]{32}", snapshot
    ):
        raise ValueError("Invalid checkpoint snapshot location")
    # Commit pointers/status only after their referenced snapshots and weights are local.
    files.sort(key=lambda f: (f["name"] in {"resume.json", "status.json"}, f["name"]))
    objects = output / "objects"
    objects.mkdir(exist_ok=True)
    for item in files:
        relative = safe_relative(item["name"])
        target = output / "artifacts" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not 0 <= item["size"] <= 5 * 1024**3 or not re.fullmatch(
            r"[a-f0-9]{64}", item["sha256"]
        ):
            raise ValueError("Invalid artifact inventory")
        object_path = objects / item["sha256"]
        client.download(
            snapshot.lstrip("/") + "/" + item["name"],
            object_path,
            item["sha256"],
            item["size"],
        )
        if not target.exists() or digest(target) != item["sha256"]:
            temporary = target.with_name(target.name + ".writing")
            temporary.unlink(missing_ok=True)
            try:
                os.link(object_path, temporary)
            except OSError:
                shutil.copyfile(object_path, temporary)
            temporary.replace(target)
    inventory = output / "inventory.json"
    if inventory.exists():
        write(output / "previous-inventory.json", json.loads(inventory.read_text()))
    write(output / "inventory.json", files)
    previous = output / "previous-inventory.json"
    retained = {item["sha256"] for item in files}
    if previous.exists():
        retained.update(item["sha256"] for item in json.loads(previous.read_text()))
    for candidate in objects.iterdir():
        if re.fullmatch(r"[a-f0-9]{64}", candidate.name) and candidate.name not in retained:
            try:
                candidate.unlink()
            except PermissionError:
                pass  # Unreferenced object can be reclaimed later; do not lose a valid snapshot.
    return listing["job"]


@contextmanager
def run_lock(output):
    import msvcrt

    output.mkdir(parents=True, exist_ok=True)
    path = output / "controller.lock"
    handle = path.open("a+b")
    locked = False
    try:
        if path.stat().st_size == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        locked = True
        yield
    finally:
        if locked:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        handle.close()


def restore_inventory(output):
    """Upload the committed current resume slot; retain other slots locally."""
    files = json.loads((output / "inventory.json").read_text())
    pointers = [item for item in files if item["name"] == "resume.json"]
    if not pointers:
        return files
    pointer = output / "objects" / pointers[0]["sha256"]
    if digest(pointer) != pointers[0]["sha256"]:
        raise ValueError("Committed resume pointer checksum mismatch")
    resume = json.loads(pointer.read_text())
    if not re.fullmatch(r"resume-[01]\.pt", resume.get("file", "")):
        raise ValueError("Unexpected resume slot")
    target = [item for item in files if item["name"] == resume["file"]]
    if len(target) != 1 or target[0]["sha256"] != resume["sha256"]:
        raise ValueError("Committed inventory does not contain referenced resume state")
    return [
        item
        for item in files
        if not re.fullmatch(r"resume-[01]\.pt", item["name"]) or item["name"] == resume["file"]
    ]


def controller(args):
    with run_lock(args.output.resolve()):
        for reconnect in range(7):
            args._network_reconnect = reconnect > 0
            result = _controller(args)
            if not result or args.command != "run":
                return result
            path = args.output / "run.json"
            config = json.loads(path.read_text())
            transient = (
                config.get("error_type")
                in {
                    "ConnectionError",
                    "ConnectTimeout",
                    "ReadTimeout",
                    "Timeout",
                    "ProxyError",
                    "ChunkedEncodingError",
                }
                or config.get("error_code") == "tls_eof"
                or bool(
                    re.fullmatch(
                        r"(?:api|mcp|proxy)_http_(?:408|429|500|502|503|504)",
                        config.get("error_code", ""),
                    )
                )
            )
            deadline = config.get("started_at", 0) + config["max_hours"] * 3600
            if (
                not transient
                or reconnect == 6
                or time.time() >= deadline
                or (args.output / "stop.request").exists()
            ):
                return result
            config.update(
                state="running",
                phase="waiting_network",
                network_reconnects=reconnect + 1,
                heartbeat_at=time.time(),
            )
            write(path, config)
            # Re-enter the same idempotent stage, reusing runtime/verified chunks/launch marker.
            # Never retry teacher calls, relax TLS, or reset the original deadline/attempt limit.
            print(
                json.dumps({"phase": "waiting_network", "network_reconnects": reconnect + 1}),
                flush=True,
            )
            for _ in range(min(5 * (reconnect + 1), 30)):
                if time.time() >= deadline or (args.output / "stop.request").exists():
                    break
                time.sleep(1)
        return 1


def _controller(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    config_path = output / "run.json"
    if config_path.exists():
        config = json.loads(config_path.read_text())
        if (
            config["bundle_sha256"] != digest(args.bundle)
            or config["epochs"] != args.epochs
            or config["transfer_test"] != args.transfer_test
        ):
            raise ValueError("Run identity changed; choose a new output")
    else:
        config = {
            "run_id": uuid.uuid4().hex[:16],
            "bundle": str(args.bundle.resolve()),
            "bundle_sha256": digest(args.bundle),
            "epochs": args.epochs,
            "transfer_test": args.transfer_test,
            "created_at": time.time(),
            "max_hours": args.max_hours,
            "max_runtimes": getattr(args, "max_runtimes", 2),
            "attempts": [],
            "state": "prepared",
        }
        if not args.transfer_test:
            config["dataset"] = inspect_bundle(args.bundle, args.bundle_sha256)
            if config["bundle_sha256"] != args.bundle_sha256:
                raise ValueError("Archive digest mismatch")
        write(config_path, config)
    if args.command == "plan":
        print(json.dumps(config, indent=2))
        return 0
    if config["state"] == "finished":
        print("This run is finished; artifacts are already local.")
        return 0
    if not getattr(args, "_network_reconnect", False):
        (output / "stop.request").unlink(missing_ok=True)
    settings = json.loads((CONTROL / "config.json").read_text(encoding="utf-8-sig"))
    client = None
    started = config.setdefault("started_at", time.time())
    deadline = started + config["max_hours"] * 3600

    def status(phase, **extra):
        config.update(phase=phase, heartbeat_at=time.time(), **extra)
        write(config_path, config)
        with (output / "events.jsonl").open("a", encoding="utf-8") as events:
            events.write(json.dumps({"phase": phase, "at": time.time(), **extra}) + "\n")
        print(json.dumps({"phase": phase, **extra}), flush=True)

    config.pop("error_type", None)
    for key in ("error_code", "failed_phase", "operation_status_code", "operation_reason"):
        config.pop(key, None)
    # Cleanup confirmation describes the current allocation, never a previous VM.
    config["cleanup_confirmed"] = False
    for key in ("cleanup_reason", "cleanup_checked_at"):
        config.pop(key, None)
    status("resuming_controller", state="running")
    try:
        if config["attempts"] and ((output / "stop.request").exists() or time.time() >= deadline):
            client = Colab(settings["quota_project"], config["attempts"][-1]["runtime"])
            if (output / "stop.request").exists():
                raise KeyboardInterrupt
            raise TimeoutError("Training wall-clock budget exhausted")
        while time.time() < deadline:
            attempts = config["attempts"]
            if attempts:
                attempt = attempts[-1]
                client = Colab(settings["quota_project"], attempt["runtime"])
                alive = client.exists()
            else:
                alive = False
            if not alive:
                if len(attempts) >= config.get("max_runtimes", 2):
                    raise RuntimeError("Runtime replacement budget exhausted")
                attempt = {
                    "runtime": "runtimes/kol-train-" + uuid.uuid4().hex[:16],
                    "request_id": str(uuid.uuid4()),
                }
                attempts.append(attempt)
                client = Colab(settings["quota_project"], attempt["runtime"])
                status(
                    "creating_runtime",
                    state="running",
                    uploaded_bytes=0,
                    restored_bytes=0,
                    hardware=None,
                    remote_phase=None,
                )
                client.create(CPU_SPEC if args.transfer_test else GPU_SPEC, attempt["request_id"])
            client.upload_parallelism = config.get("upload_parallelism", 4)
            if not attempt.get("prepared"):
                client.deadline = deadline
                client.stop_file = output / "stop.request"
                remote = "/content/kol-auto-" + config["run_id"]
                status("preparing_remote")
                client.execute(
                    "import os,json\nos.makedirs("
                    + repr(remote + "/persist")
                    + ",exist_ok=True)\nprint('{}')"
                )
                if not args.transfer_test:
                    config["hardware"] = client.execute(
                        "import torch,json\nassert torch.cuda.is_available(),'GPU required'\n"
                        "print(json.dumps({'gpu':torch.cuda.get_device_name(0),'torch':torch.__version__}))"
                    )
                status("uploading_bundle")
                client.upload(
                    args.bundle,
                    remote.lstrip("/") + "/bundle.zip",
                    lambda count: status(
                        "uploading_bundle",
                        uploaded_bytes=count,
                        bundle_bytes=args.bundle.stat().st_size,
                        upload_parallelism=client.upload_parallelism,
                    ),
                )
                client.upload(
                    Path(__file__).with_name("colab_remote_job.py"),
                    remote.lstrip("/") + "/worker.py",
                )
                artifacts = output / "artifacts"
                if artifacts.exists() and (output / "inventory.json").exists():
                    # Restore only a complete snapshot inventory previously verified on this machine.
                    restore_files = restore_inventory(output)
                    restore_bytes = sum(item["size"] for item in restore_files)
                    restored_bytes = 0
                    status(
                        "restoring_checkpoint",
                        restore_bytes=restore_bytes,
                        restored_bytes=0,
                    )
                    expected = {item["name"]: item["sha256"] for item in restore_files}
                    verified = client.execute(
                        "import json,hashlib\nfrom pathlib import Path\nroot=Path("
                        + repr(remote + "/persist")
                        + ")\n"
                        "expected=json.loads(" + repr(json.dumps(expected)) + ")\n"
                        "def _restore_sha(f):\n h=hashlib.sha256()\n with f.open('rb') as s:\n  while b:=s.read(4194304): h.update(b)\n return h.hexdigest()\n"
                        "print(json.dumps([name for name,sha in expected.items() if (root/name).is_file() and _restore_sha(root/name)==sha]))"
                    )
                    for item in restore_files:
                        name = safe_relative(item["name"])
                        source = output / "objects" / item["sha256"]
                        if digest(source) != item["sha256"]:
                            raise ValueError("Local resume artifact changed")
                        if item["name"] in verified:
                            restored_bytes += item["size"]
                            status(
                                "restoring_checkpoint",
                                restore_bytes=restore_bytes,
                                restored_bytes=restored_bytes,
                            )
                            continue
                        parent = str((Path(remote) / "persist" / name).parent).replace("\\", "/")
                        client.execute(
                            "import os,json\nos.makedirs("
                            + repr(parent)
                            + ",exist_ok=True)\nprint('{}')"
                        )
                        client.upload(
                            source,
                            remote.lstrip("/") + "/persist/" + item["name"],
                            lambda count: status(
                                "restoring_checkpoint",
                                restore_bytes=restore_bytes,
                                restored_bytes=restored_bytes + count,
                            ),
                        )
                        restored_bytes += item["size"]
                        status(
                            "restoring_checkpoint",
                            restore_bytes=restore_bytes,
                            restored_bytes=restored_bytes,
                        )
                attempt["prepared"] = True
                status("starting_remote_job")
            remote = "/content/kol-auto-" + config["run_id"]
            seconds = max(1, int(deadline - time.time()))
            launch = {
                "root": remote,
                "sha": config["bundle_sha256"],
                "epochs": config["epochs"],
                "seconds": seconds,
                "test": args.transfer_test,
            }
            client.execute(
                "import json,os,subprocess,sys\nfrom pathlib import Path\np=json.loads("
                + repr(json.dumps(launch))
                + ")\n"
                "r=Path(p['root'])\nmarker=r/'launch.json'\n"
                "if not marker.exists():\n"
                " cmd=[sys.executable,'-u',str(r/'worker.py'),'--root',str(r),'--bundle-sha',p['sha'],"
                "'--epochs',str(p['epochs']),'--seconds',str(p['seconds'])]\n"
                " if p['test']: cmd.append('--transfer-test')\n"
                " with (r/'worker.log').open('ab') as log:\n"
                "  proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)\n"
                " marker.write_text(json.dumps({'pid':proc.pid}))\nprint('{}')"
            )
            status("monitoring")
            failures = 0
            while time.time() < deadline:
                if (output / "stop.request").exists():
                    raise KeyboardInterrupt
                if not client.exists():
                    status("runtime_lost")
                    break
                try:
                    job = sync(client, remote, output)
                    failures = 0
                except Exception as exc:
                    failures += 1
                    status("sync_retry", sync_failures=failures, last_sync_error=type(exc).__name__)
                    if failures >= 3:
                        raise
                    time.sleep(10)
                    continue
                progress = {}
                local_status = output / "artifacts/status.json"
                if local_status.exists():
                    progress = {
                        k: v
                        for k, v in json.loads(local_status.read_text()).items()
                        if k in {"epoch", "best_dev_micro_f1"}
                    }
                status("monitoring", remote_phase=job["phase"], **progress)
                if job["phase"] == "failed":
                    status(
                        "remote_worker_failed", remote_error_type=job.get("error_type", "unknown")
                    )
                    diagnostic = client.execute(
                        "import json\nfrom pathlib import Path\nr=Path(" + repr(remote) + ")\n"
                        "print(json.dumps({name:(r/name).read_text(errors='replace')[-16000:] "
                        "for name in ['training.log','worker.log'] if (r/name).exists()}))"
                    )
                    write(output / "remote-diagnostics.json", diagnostic)
                    raise RuntimeError("Remote worker failed: " + job.get("error_type", "unknown"))
                if job["phase"] == "finished":
                    status("verifying_results")
                    report = json.loads((output / "artifacts/metrics.json").read_text())
                    status_report = json.loads((output / "artifacts/status.json").read_text())
                    if status_report.get("state") != "finished":
                        raise ValueError("Missing finished training status")
                    if not args.transfer_test:
                        config["best_epoch"] = report["best_epoch"]
                        config["dev_micro_f1"] = report["dev"]["micro_f1"]
                        config["test_micro_f1"] = (report.get("test") or {}).get("micro_f1")
                        folder = Path(status_report["best_checkpoint_dir"]).name
                        if not re.fullmatch(r"best-epoch-\d{2}|best-model", folder):
                            raise ValueError("Unexpected checkpoint directory")
                        best = output / "artifacts" / folder
                        config["training_mode"] = report.get(
                            "training_mode", "gpu-full-encoder-fp16-bridge-v1"
                        )
                        if "selected_head" in report:
                            config["selected_head"] = report["selected_head"]
                        required = [
                            "encoder.safetensors",
                            "head.safetensors",
                            "normalization.npz",
                            "config.json",
                            "encoder-config.json",
                            "vocab.txt",
                            "bpe.codes",
                        ]
                        if report.get("training_mode") == "phobert-hierarchical-v1":
                            required += ["child-head.safetensors", "hierarchy-config.json"]
                            config["hierarchy"] = report["hierarchy"]
                        if not all((best / name).is_file() for name in required):
                            raise ValueError("Incomplete predictor checkpoint")
                        config["best_checkpoint_dir"] = str(best)
                        baseline_path = (
                            ROOT
                            / "data/training/phobert-broad-v1-20261219/training-metrics-v2-tail2.json"
                        )
                        if baseline_path.exists():
                            baseline = json.loads(baseline_path.read_text())
                            config["comparison"] = {
                                "selection_split": "dev",
                                "baseline_dev_micro_f1": baseline["dev"]["micro_f1"],
                                "candidate_dev_micro_f1": report["dev"]["micro_f1"],
                                "improves_dev_micro_f1": report["dev"]["micro_f1"]
                                > baseline["dev"]["micro_f1"],
                                "deployed": False,
                            }
                    status("cleaning_up")
                    client.delete_owned()
                    status("finished", state="finished", cleanup_confirmed=True)
                    return 0
                time.sleep(20)
        raise TimeoutError("Training wall-clock budget exhausted")
    except BaseException as exc:
        # Keep remote checkpoint on controller/network failure; never delete before verified download.
        failed_phase = config.get("phase")
        diagnostic = {}
        if isinstance(exc, ColabCreationError):
            diagnostic["operation_status_code"] = exc.operation_status_code
            diagnostic["operation_reason"] = exc.operation_reason
        status(
            "needs_attention",
            state="needs_attention",
            error_type=type(exc).__name__,
            error_code=network_error_code(exc),
            failed_phase=failed_phase,
            **diagnostic,
        )
        if client and isinstance(exc, (KeyboardInterrupt, TimeoutError)):
            try:
                if not client.exists():
                    status("stopped", state="stopped", cleanup_confirmed=True)
                    return 1
                remote = "/content/kol-auto-" + config["run_id"]
                client.execute(
                    "import json,os,signal\nfrom pathlib import Path\nr=Path("
                    + repr(remote)
                    + ")\n"
                    "p=r/'launch.json'\n"
                    "if p.exists():\n"
                    " try: os.killpg(json.loads(p.read_text())['pid'],signal.SIGTERM)\n"
                    " except ProcessLookupError: pass\nprint('{}')"
                )
                sync(client, remote, output)
                client.delete_owned()
                status("stopped", state="stopped", cleanup_confirmed=True)
            except Exception:
                status("needs_attention", cleanup_confirmed=False)
        return 1
    finally:
        if client:
            client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "run", "status", "stop", "probe-upload"])
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--bundle-sha256")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--max-hours", type=float, default=6)
    parser.add_argument("--max-runtimes", type=int, choices=[1, 2], default=2)
    parser.add_argument("--transfer-test", action="store_true")
    args = parser.parse_args()
    if args.command == "probe-upload":
        try:
            with run_lock(args.output):
                run = json.loads((args.output / "run.json").read_text())
                if (
                    run.get("state") != "needs_attention"
                    or run.get("failed_phase") != "uploading_bundle"
                    or run.get("error_code") not in {"tls_error", "tls_eof"}
                    or not re.fullmatch(r"[a-f0-9]{16}", run["run_id"])
                    or time.time() >= run["started_at"] + run["max_hours"] * 3600
                    or (args.output / "stop.request").exists()
                ):
                    raise ValueError("Upload probe is not eligible")
                bundle = Path(run["bundle"])
                if digest(bundle) != run["bundle_sha256"]:
                    raise ValueError("Bundle checksum mismatch")
                settings = json.loads((CONTROL / "config.json").read_text(encoding="utf-8-sig"))
                client = Colab(settings["quota_project"], run["attempts"][-1]["runtime"])
                try:
                    if not client.exists():
                        raise ValueError("Owned runtime is absent")
                    client.deadline = run["started_at"] + run["max_hours"] * 3600
                    client.stop_file = args.output / "stop.request"
                    index = min(
                        run.get("uploaded_bytes", 0) // CHUNK, (bundle.stat().st_size - 1) // CHUNK
                    )
                    with bundle.open("rb") as stream:
                        stream.seek(index * CHUNK)
                        chunk = stream.read(CHUNK)
                    part = f"content/kol-auto-{run['run_id']}/bundle.zip.part-{index:05}"
                    client.upload_parallelism = 1
                    client.upload_parts([(part, chunk)])
                    expected = hashlib.sha256(chunk).hexdigest()
                    proof = client.execute(
                        "import hashlib,json\nfrom pathlib import Path\np=Path("
                        + repr("/" + part)
                        + ")\nprint(json.dumps({'verified':hashlib.sha256(p.read_bytes()).hexdigest()=="
                        + repr(expected)
                        + "}))"
                    )
                    if proof.get("verified") is not True:
                        raise ValueError("Probe chunk checksum mismatch")
                    proof.update(
                        run_id=run["run_id"],
                        runtime=client.owned,
                        size=len(chunk),
                        part_index=index,
                        at=time.time(),
                    )
                    print(json.dumps(proof))
                finally:
                    client.close()
            return 0
        except Exception as exc:
            print(
                json.dumps(
                    {
                        "verified": False,
                        "error_type": type(exc).__name__,
                        "error_code": network_error_code(exc),
                    }
                )
            )
            return 1
    if args.command == "status":
        print((args.output / "run.json").read_text(encoding="utf-8"))
        return 0
    if args.command == "stop":
        (args.output / "stop.request").touch()
        print("Stop requested; controller will preserve artifacts and require attention.")
        return 0
    if not args.bundle or not 1 <= args.epochs <= 8 or not 0 < args.max_hours <= 6:
        parser.error("Bundle required; epochs 1-8 and wall-clock limit up to 6 hours")
    try:
        return controller(args)
    except Exception as exc:
        print("Controller failed (" + type(exc).__name__ + "); no credential details printed.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
