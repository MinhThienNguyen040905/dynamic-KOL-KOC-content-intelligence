import json
import shutil
import sqlite3
import subprocess

import pytest
from fastapi.testclient import TestClient

from kol.training_dashboard import STATIC, create_app, snapshot, stage_timings


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_campaign_deadline_displays_specific_error(tmp_path):
    root = tmp_path / "campaign"
    save(
        root / "campaign.json",
        {"state": "needs_attention", "error_type": "CampaignDeadlineExceeded"},
    )
    assert "hết thời gian" in snapshot(root)["error_note"]
    save(root / "campaign.json", {"state": "running", "error_type": "CampaignDeadlineExceeded"})
    assert snapshot(root)["error_note"] is None


def render_warning_text(payloads):
    executable = shutil.which("node")
    if not executable:
        pytest.skip("Node is required to exercise the real dashboard renderer")
    harness = """
const fs = require('fs'), vm = require('vm');
const payloads = JSON.parse(fs.readFileSync(0, 'utf8'));
class Element {
  constructor(){this.value='';this.children=[];}
  set textContent(value){this.value=String(value);this.children=[];}
  get textContent(){return this.value+this.children.map(c=>typeof c==='string'?c:c.textContent).join('');}
  append(...children){this.children.push(...children);}
  replaceChildren(...children){this.value='';this.children=children;}
  setAttribute(){}
}
const elements = new Map();
const context = {document:{
  getElementById(id){if(!elements.has(id))elements.set(id,new Element());return elements.get(id);},
  createElement(){return new Element();},createElementNS(){return new Element();}
},fetch:()=>new Promise(()=>{}),setTimeout:()=>{}};
vm.createContext(context);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
const text = payloads.map(payload=>{context.render(payload);return elements.get('warnings').textContent;});
process.stdout.write(JSON.stringify(text));
"""
    result = subprocess.run(
        [executable, "-e", harness, str(STATIC / "training.js")],
        input=json.dumps(payloads, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_snapshot_separates_round_counts_and_exposes_only_monitor_fields(tmp_path):
    root = tmp_path / "campaign"
    save(
        root / "campaign.json",
        {
            "state": "running",
            "stage": "training_colab",
            "round": 2,
            "rounds": [{"number": 1, "done": True}, {"number": 2}],
            "identity": {"api_cap": 200, "credential": "secret-must-not-leak"},
        },
    )
    for number, count in ((1, 3), (2, 2)):
        folder = root / f"round-{number:02}"
        save(
            folder / "selected-creators.json",
            [{"display_name": "Ánh Dương <script>", "url": "javascript:alert(1)"}],
        )
        raw = folder / "raw/creator-00/content.jsonl"
        raw.parent.mkdir(parents=True)
        raw.write_text("{}\n" * count)
    save(
        root / "round-02/training/run.json",
        {
            "phase": "sync_retry",
            "runtime_token": "secret-must-not-leak",
            "best_checkpoint_dir": "private-path",
            "heartbeat_at": 9999999999,
        },
    )
    with sqlite3.connect(root / "teacher.sqlite3") as connection:
        connection.execute("CREATE TABLE calls (round INTEGER,proposal TEXT,error TEXT)")
        connection.executemany(
            "INSERT INTO calls VALUES (?,?,?)", [(1, "{}", None), (2, None, "error")]
        )
    result = snapshot(root)
    assert result["totals"] == {
        "raw": 5,
        "reserved": 2,
        "proposals": 1,
        "errors": 1,
        "http_requests": 2,
    }
    assert result["rounds"][1]["annotation"]["errors"] == 1
    assert result["rounds"][0]["creators"][0]["url"] is None
    assert result["rounds"][0]["creators"][0]["name"] == "Ánh Dương <script>"
    assert result["warnings"]
    assert "secret-must-not-leak" not in json.dumps(result)
    assert "private-path" not in json.dumps(result)


def test_missing_or_partial_state_is_read_only_and_does_not_claim_running(tmp_path):
    missing = tmp_path / "missing"
    assert snapshot(missing)["state"] == "unknown"
    assert not missing.exists()
    missing.mkdir()
    (missing / "campaign.json").write_text('{"state":')
    assert snapshot(missing)["warnings"]


def test_colab_upload_timeout_explains_parent_runtime_error_without_disclosing_tokens(tmp_path):
    root = tmp_path / "autolearn/campaign"
    state = {
        "state": "needs_attention",
        "stage": "needs_attention",
        "round": 1,
        "heartbeat_at": 200,
        "error_type": "RuntimeError",
        "rounds": [{"number": 1}],
    }
    save(root / "campaign.json", state)
    save(
        root / "round-01/training/run.json",
        {
            "state": "needs_attention",
            "phase": "needs_attention",
            "error_type": "ConnectTimeout",
            "heartbeat_at": 199,
            "uploaded_bytes": 60,
            "bundle_bytes": 100,
            "runtime_token": "secret",
        },
    )
    report = snapshot(root)
    assert "Colab" in report["error_note"] and "60%" in report["error_note"]
    assert "secret" not in json.dumps(report)
    generic = {**report, "error_note": None}
    running = {**report, "state": "running", "stage": "training_colab", "error_note": None}
    explained, fallback, resumed = render_warning_text([report, generic, running])
    assert report["error_note"] in explained
    assert "RuntimeError" not in explained
    assert "RuntimeError" in fallback
    assert "Cần kiểm tra" not in resumed
    state.update(state="running", stage="training_colab")
    save(root / "campaign.json", state)
    assert snapshot(root)["error_note"] is None


def test_tls_failure_during_restore_has_specific_explanation(tmp_path):
    root = tmp_path / "autolearn/campaign"
    save(
        root / "campaign.json",
        {
            "state": "needs_attention",
            "round": 1,
            "heartbeat_at": 200,
            "error_type": "RuntimeError",
            "rounds": [{"number": 1}],
        },
    )
    save(
        root / "round-01/training/run.json",
        {
            "state": "needs_attention",
            "error_type": "SSLError",
            "heartbeat_at": 199,
            "uploaded_bytes": 100,
            "bundle_bytes": 100,
            "restored_bytes": 21,
            "restore_bytes": 100,
            "error_code": "tls_certificate",
            "exception_text": "secret-never-render",
        },
    )
    report = snapshot(root)
    assert "TLS" in report["error_note"] and "21%" in report["error_note"]
    assert "chứng chỉ" in report["error_note"]
    assert "secret-never-render" not in json.dumps(report)
    assert report["error_note"] in render_warning_text([report])[0]
    save(
        root / "round-01/training/run.json",
        {
            "state": "needs_attention",
            "error_type": "ValueError",
            "heartbeat_at": 199,
            "failed_phase": "uploading_bundle",
            "exception_text": "secret-never-render",
        },
    )
    report = snapshot(root)
    assert "tải gói training" in report["error_note"]
    assert "secret-never-render" not in json.dumps(report)


def test_creation_rejected_without_gpu_returns_status_and_explains_budget(tmp_path):
    root = tmp_path / "autolearn/campaign"
    save(
        root / "campaign.json",
        {
            "state": "needs_attention",
            "round": 1,
            "heartbeat_at": 200,
            "error_type": "RuntimeError",
            "rounds": [{"number": 1}],
        },
    )
    save(
        root / "round-01/training/run.json",
        {
            "state": "needs_attention",
            "error_type": "RuntimeError",
            "heartbeat_at": 199,
            "failed_phase": "creating_runtime",
            "error_code": "runtime_creation_rejected",
            "operation_status_code": 8,
            "hardware": None,
            "attempts": [{"runtime": "private-1"}, {"runtime": "private-2"}],
            "max_runtimes": 2,
        },
    )
    response = TestClient(create_app(root)).get("/api/status")
    assert response.status_code == 200
    report = response.json()
    assert report["rounds"][0]["training"]["gpu"] is None
    assert "từ chối tạo runtime" in report["error_note"]
    assert "RESOURCE_EXHAUSTED" in report["error_note"]
    assert "2/2" in report["error_note"] and "Đã hết lượt" in report["error_note"]
    assert "private-1" not in json.dumps(report)
    assert report["error_note"] in render_warning_text([report])[0]
    run_path = root / "round-01/training/run.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    save(
        run_path,
        {**run, "operation_status_code": 9, "operation_reason": "QUOTA_EXCEEDED_USAGE_TIME"},
    )
    report = snapshot(root)
    assert "hết hạn mức thời gian sử dụng GPU" in report["error_note"]
    assert "FAILED_PRECONDITION" in report["error_note"]


def test_current_teacher_connection_error_has_explanation_and_clears_on_resume(tmp_path):
    root = tmp_path / "autolearn/campaign"
    state = {
        "state": "needs_attention",
        "stage": "needs_attention",
        "heartbeat_at": 200,
        "error_type": "RuntimeError",
        "rounds": [],
    }
    save(root / "campaign.json", state)
    with sqlite3.connect(root / "teacher.sqlite3") as c:
        c.execute("CREATE TABLE calls(round INTEGER,proposal TEXT,error TEXT)")
        c.execute("CREATE TABLE batches(error TEXT,reserved_at REAL)")
        c.execute("INSERT INTO batches VALUES (?,?)", ("beeknoee_connection_failed_no_retry", 100))
    report = snapshot(root)
    assert "Kết nối API" in report["error_note"]
    state.update(state="running", stage="labeling")
    save(root / "campaign.json", state)
    assert snapshot(root)["error_note"] is None


def test_bootstrap_gpu_progress_is_visible_without_exposing_runtime_tokens(tmp_path):
    root = tmp_path / "autolearn/campaign"
    save(root / "campaign.json", {"rounds": []})
    save(tmp_path / "continual/main/state.json", {"stage": "training_colab_bootstrap"})
    save(
        tmp_path / "continual/main/phobert-bootstrap/training/run.json",
        {
            "phase": "uploading_bundle",
            "hardware": {"gpu": "Tesla T4"},
            "uploaded_bytes": 4,
            "bundle_bytes": 40,
            "runtime_token": "secret-must-not-leak",
        },
    )
    report = snapshot(root)
    assert report["bootstrap_training"]["gpu"] == "Tesla T4"
    assert report["bootstrap_training"]["uploaded_bytes"] == 4
    assert "secret-must-not-leak" not in json.dumps(report)
    save(
        tmp_path / "continual/main/phobert-bootstrap/training/run.json",
        {
            "phase": "creating_runtime",
            "hardware": None,
        },
    )
    assert snapshot(root)["bootstrap_training"]["gpu"] is None


def test_local_dashboard_routes_do_not_allow_mutations_or_file_access(tmp_path):
    client = TestClient(create_app(tmp_path))
    assert client.get("/").status_code == 200
    assert client.get("/training.js").status_code == 200
    response = client.get("/api/status")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert client.post("/api/status").status_code == 405
    assert client.get("/api/files?path=.env.beeknoee").status_code == 404
    assert not (tmp_path / "teacher.sqlite3").exists()


def test_experiments_match_campaign_dataset_and_do_not_expose_private_config(tmp_path):
    root = tmp_path / "autolearn/campaign"
    save(root / "campaign.json", {"rounds": [{"number": 1}]})
    save(root / "round-01/dataset/manifest.json", {"dataset_digest": "dataset-a"})
    for name, digest in (("lexical-current", "dataset-a"), ("lexical-other", "dataset-b")):
        folder = tmp_path / "improvements" / name
        save(
            folder / "run-config.json",
            {"dataset_digest": digest, "policy": "tfidf", "private": "do-not-expose"},
        )
        save(folder / "status.json", {"state": "finished"})
        save(
            folder / "metrics.json",
            {"selected": "word_char", "dev": {"micro_f1": 0.63}, "deployed": False},
        )
    result = snapshot(root)
    assert len(result["experiments"]) == 1
    assert result["experiments"][0]["dev_micro_f1"] == 0.63
    assert "do-not-expose" not in json.dumps(result)


def test_dashboard_follows_active_supervisor_without_exposing_paths(tmp_path):
    root = tmp_path / "autolearn/old-campaign"
    save(root / "campaign.json", {"state": "finished", "rounds": []})
    name = "kol-continuous-20261220-001"
    save(
        tmp_path / "autolearn" / name / "campaign.json",
        {"state": "running", "stage": "crawling", "rounds": []},
    )
    save(
        tmp_path / "continual/main/state.json",
        {
            "state": "running",
            "active_campaign": name,
            "best_checkpoint": "private",
            "best_metrics": str(tmp_path / "improvements/best/metrics.json"),
            "policy": {"daily_api_cap": 200},
        },
    )
    save(tmp_path / "improvements/best/metrics.json", {"dev": {"micro_f1": 0.64}})
    result = snapshot(root)
    assert result["campaign"] == name and result["watched_campaign"] == "old-campaign"
    assert result["supervisor"]["best_dev_micro_f1"] == 0.64
    assert "private" not in json.dumps(result)


def test_platform_counts_keep_probe_records_separate_from_campaign(tmp_path):
    root = tmp_path / "autolearn/campaign"
    save(root / "campaign.json", {"rounds": [{"number": 1}]})
    raw = root / "round-01/raw/creator-00/content.jsonl"
    raw.parent.mkdir(parents=True)
    raw.write_text('{"source":"tiktok"}\n{"source":"facebook"}\n')
    save(
        root / "round-01/selected-creators.json",
        [{"url": "https://www.tiktok.com/@creator", "display_name": "Creator"}],
    )
    save(
        tmp_path / "platform-probes/day/tiktok/manifest.json",
        {"status": "completed", "content_count": 1},
    )
    result = snapshot(root)
    assert result["totals"]["raw"] == 2
    assert result["rounds"][0]["platform_counts"] == {"tiktok": 1, "facebook": 1}
    assert result["rounds"][0]["creators"][0]["platform"] == "tiktok"
    assert result["platform_probes"][0]["records"] == 1


def test_hierarchy_panel_uses_separate_candidate_registry(tmp_path):
    root = tmp_path / "autolearn/campaign"
    save(root / "campaign.json", {"state": "running", "stage": "training_hierarchy", "rounds": []})
    folder = tmp_path / "improvements/hierarchy"
    save(
        folder / "metrics.json",
        {
            "trained_broad_nodes": 16,
            "trained_child_nodes": 122,
            "untrained_child_nodes": 141,
            "dev": {"children": {"micro_f1": 0.45}},
            "deployed": False,
        },
    )
    save(folder / "best-model/config.json", {"taxonomy": {"version": "draft-0.2"}})
    save(
        tmp_path / "hierarchy/best.json",
        {"metrics": str(folder / "metrics.json"), "checkpoint": "private-path"},
    )
    result = snapshot(root)
    assert result["hierarchy"]["trained_child_nodes"] == 122
    assert result["hierarchy"]["currently_training"]
    assert "private-path" not in json.dumps(result)


def test_timing_separates_active_work_from_finished_wait():
    events = [
        {"stage": "crawling", "at": 100},
        {"stage": "labeling", "at": 160},
        {"stage": "training_lexical", "at": 400},
        {"stage": "finished", "at": 404},
    ]
    assert stage_timings(events, 1000) == {"crawling": 60, "labeling": 240, "training_lexical": 4}
