"""Bounded CPU-only Colab smoke test through REST and hosted MCP."""

import argparse
import json
import re
import time
import uuid
from pathlib import Path

from kol.colab_control import load_credentials

API = "https://colaboratory.googleapis.com/"
CPU_SPEC = {"variant": "VARIANT_CPU", "accelerator": "NONE", "shape": "SHAPE_STANDARD"}
CODE = (
    "import json, platform\n"
    "value = sum(i*i for i in range(10))\n"
    "assert value == 285\n"
    "print(json.dumps({'marker': 'kol-colab-cpu-smoke-v1', "
    "'sum_squares': value, 'python': platform.python_version(), 'system': platform.system()}))\n"
)


def decode_transport(text):
    """MCP may return ordinary JSON or SSE notifications followed by a terminal result."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    data = []
    for line in text.splitlines() + [""]:
        if line.startswith("data:"):
            data.append(line[5:].lstrip())
        elif not line and data:
            message = json.loads("\n".join(data))
            data = []
            if "id" in message and ("result" in message or "error" in message):
                return message
    raise RuntimeError("Missing terminal MCP stream result")


def decode_mcp(body):
    """Extract structured payload without forwarding arbitrary content or credentials."""
    if body.get("error") or body.get("result", {}).get("isError"):
        raise RuntimeError("Hosted MCP returned an error")
    result = body.get("result", {})
    if "structuredContent" in result:
        return result["structuredContent"]
    for part in result.get("content", []):
        if part.get("type") == "text":
            try:
                return json.loads(part["text"])
            except (ValueError, KeyError):
                continue
    raise RuntimeError("Missing structured MCP result")


def verify_execution(result):
    if result.get("executionError") or result.get("outputTruncated"):
        raise RuntimeError("Remote execution failed or was truncated")
    for line in result.get("stdout", "").splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if value.get("marker") == "kol-colab-cpu-smoke-v1" and value.get("sum_squares") == 285:
            return {k: value.get(k) for k in ("marker", "sum_squares", "python", "system")}
    raise RuntimeError("Remote calculation result not verified")


def cleanup_runtime(session, owned_name):
    if not re.fullmatch(r"runtimes/kol-cpu-smoke-[a-f0-9]{16}", owned_name):
        raise ValueError("Refusing to delete a runtime outside this smoke test")
    response = session.delete(API + "v1beta/" + owned_name, timeout=30, allow_redirects=False)
    if response.status_code not in {200, 204, 404}:
        return {"confirmed_absent": False, "http_status": response.status_code}
    response = session.get(API + "v1beta/" + owned_name, timeout=30, allow_redirects=False)
    return {"confirmed_absent": response.status_code == 404, "http_status": response.status_code}


def main():
    from google.auth.transport.requests import AuthorizedSession

    root = Path(__file__).resolve().parents[4]
    local = root / ".local" / "colab-control"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quota-project")
    args = parser.parse_args()
    settings = json.loads((local / "config.json").read_text(encoding="utf-8-sig"))
    quota_project = args.quota_project or settings["quota_project"]
    credentials = load_credentials(local / "token.dpapi")
    run_id = uuid.uuid4().hex[:16]
    owned_name = "runtimes/kol-cpu-smoke-" + run_id
    report = {"state": "starting", "runtime": owned_name, "spec": CPU_SPEC}
    report_path = local / ("cpu-smoke-" + run_id + ".json")

    def save(phase):
        report["phase"] = phase
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(phase, flush=True)

    def checked_json(response):
        if response.status_code != 200:
            raise RuntimeError("HTTP " + str(response.status_code))
        return response.json()

    def call_mcp(session, name, arguments):
        response = session.post(
            API + "mcp",
            json={
                "jsonrpc": "2.0",
                "id": uuid.uuid4().hex,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
            headers={"Accept": "application/json, text/event-stream"},
            timeout=60,
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise RuntimeError("MCP HTTP " + str(response.status_code))
        return decode_mcp(decode_transport(response.text))

    requested = False
    with AuthorizedSession(credentials, max_refresh_attempts=0) as session:
        session.headers["x-goog-user-project"] = quota_project
        try:
            save("checking_cpu_eligibility")
            specs = checked_json(session.get(API + "v1beta/runtimespecs", timeout=30))
            if not any(
                r.get("eligible") and r.get("key") == CPU_SPEC
                for r in specs.get("runtimeSpecs", [])
            ):
                raise RuntimeError("Standard CPU is not eligible")
            before = checked_json(session.get(API + "v1beta/runtimes", timeout=30))
            report["existing_runtime_count"] = len(before.get("runtimes", []))
            if any(r.get("name") == owned_name for r in before.get("runtimes", [])):
                raise RuntimeError("Runtime ID collision")
            save("creating_cpu_runtime")
            requested = True
            operation = checked_json(
                session.post(
                    API + "v1beta/runtimes",
                    params={"requestId": str(uuid.uuid4()), "runtimeId": owned_name.split("/")[1]},
                    json={"runtimeSpec": CPU_SPEC},
                    timeout=45,
                    allow_redirects=False,
                )
            )
            deadline = time.monotonic() + 180
            while not operation.get("done"):
                name = operation.get("name", "")
                if not re.fullmatch(r"operations/[A-Za-z0-9_./-]+", name):
                    raise RuntimeError("Unexpected operation name")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Runtime creation timed out")
                time.sleep(3)
                operation = checked_json(session.get(API + "v1/" + name, timeout=30))
            if operation.get("error"):
                report["creation_error_code"] = operation["error"].get("code")
                raise RuntimeError("Runtime creation rejected")
            report["runtime_ready"] = True
            save("opening_test_session")
            remote_session = call_mcp(
                session,
                "create_session",
                {
                    "parent": owned_name,
                    "sessionId": "smoke-" + run_id,
                },
            )
            expected_session = owned_name + "/sessions/"
            if not remote_session.get("name", "").startswith(expected_session):
                raise RuntimeError("Unexpected remote session")
            save("executing_remote_calculation")
            result = call_mcp(
                session,
                "execute_code",
                {
                    "session": remote_session["name"],
                    "executionId": str(uuid.uuid4()),
                    "code": CODE,
                },
            )
            report["output"] = verify_execution(result)
            report["state"] = "passed"
        except Exception as exc:
            report["state"] = "failed"
            report["error_type"] = type(exc).__name__
            # Exception text may contain tokens/provider bodies; omit it.
        finally:
            if requested:
                save("cleaning_up_owned_runtime")
                try:
                    report["cleanup"] = cleanup_runtime(session, owned_name)
                except Exception as exc:
                    report["cleanup"] = {
                        "confirmed_absent": False,
                        "error_type": type(exc).__name__,
                    }
            save("finished")
    print(json.dumps(report, indent=2))
    print("Evidence:", report_path)
    return (
        0
        if report["state"] == "passed" and report.get("cleanup", {}).get("confirmed_absent")
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
