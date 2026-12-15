import copy
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from kol.inference_client import analyze
from kol.multimodal import PreparationRequest
from kol.ollama_service import OllamaSettings, create_app
from kol.taxonomy import load_taxonomy, taxonomy_scope
from kol.taxonomy_evolution import EvolutionSettings, EvolutionStore, NodeProposal, ProposalDecision


def content(index, creator=None):
    return PreparationRequest.model_validate(
        {
            "content": {
                "source": "facebook",
                "source_id": str(index),
                "source_revision": "r1",
                "creator_id": creator or f"creator-{index % 2}",
                "content_type": "post",
                "published_at": "2026-12-11T00:00:00Z",
                "text": f"Thí nghiệm chủ đề còn thiếu số {index}: bằng chứng chi tiết độc lập.",
            }
        }
    )


def make_client(tmp_path, *, approve=True, invalid_quote=False, fail_proposal=False):
    settings = EvolutionSettings(enabled=True, path=tmp_path / "taxonomy.sqlite3")
    captured = []

    def handler(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.21"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "llama3.2:3b", "digest": "a" * 64}]}
            )
        body = json.loads(request.content)
        captured.append(body)
        schema = body["format"]["properties"]
        payload = json.loads(body["messages"][1]["content"])
        if "proposal" in schema:
            if fail_proposal:
                raise httpx.ReadTimeout("secret provider message", request=request)
            decision = {
                "proposal": {
                    "parent_id": "technology",
                    "slug": "experimental_topic",
                    "name": "Chủ đề thử nghiệm mới",
                    "definition": "Chỉ bao gồm chủ đề thử nghiệm; loại trừ các chủ đề đã có trong cây.",
                    "novelty": "Đây là nhánh thử nghiệm được mock xác nhận còn thiếu.",
                    "evidence": [
                        {
                            "content_key": e["content_key"],
                            "quote": "quote does not exist"
                            if invalid_quote
                            else e["blocks"][0]["text"],
                        }
                        for e in payload["evidence"]
                    ],
                }
            }
        elif "approve" in schema:
            decision = {"approve": approve, "reason": "Đã kiểm tra ví dụ và các nhánh hiện có."}
        else:
            extended = any(n[1] == "Chủ đề thử nghiệm mới" for n in payload["taxonomy"])
            routing = payload.get("stage") == "route"
            decision = {
                "status": "classified" if routing or extended else "out_of_taxonomy",
                "terminal_nodes": ["technology"]
                if routing
                else ["technology.experimental_topic"]
                if extended
                else [],
                "used_modalities": ["text"],
                "evidence": [
                    {
                        "node": "technology" if routing else "technology.experimental_topic",
                        "source_id": "t0",
                        "quote": payload["sources"][0]["text"],
                    }
                ]
                if routing or extended
                else [],
            }
        return httpx.Response(
            200,
            json={
                "model": "llama3.2:3b",
                "done": True,
                "done_reason": "stop",
                "message": {"content": json.dumps(decision)},
            },
        )

    app = create_app(OllamaSettings(), httpx.MockTransport(handler), evolution_settings=settings)
    return TestClient(app), EvolutionStore(settings), captured


def send(client, request):
    response = client.post("/v2/analyze", json=request.model_dump(mode="json"))
    assert response.status_code == 200, response.text
    return response.json()


def test_automatic_activation_next_inference_client_history_restart_and_rollback(tmp_path):
    client, store, calls = make_client(tmp_path)
    for i in range(2):
        assert send(client, content(i))["evolution"]["status"] == "waiting_for_evidence"
    result = send(client, content(2))
    assert result["analysis"]["taxonomy_version"] == "draft-0.2"
    assert result["evolution"]["status"] == "activated"
    active = result["evolution"]["version"]
    tree = client.get("/v2/taxonomy").json()
    assert tree["version"] == active and tree["status"] == "experimental_auto"
    assert tree["classification_policy"]["approval"] == "pending"
    assert tree["evolution"]["proposer"].startswith("ollama/llama3.2:3b@")
    assert len(calls) == 8  # Three route/refine pairs + proposal + review, no retry.
    # External client obtains the exact version, without changing its packaged default.
    result = analyze(client, content(3))
    assert result.analysis.topic_paths == [["technology", "technology.experimental_topic"]]
    assert result.taxonomy_status == "experimental_auto"
    assert load_taxonomy().version == "draft-0.2"
    assert (
        client.get("/v2/taxonomy", params={"version": "draft-0.2"}).json()["version"] == "draft-0.2"
    )
    assert client.get("/v2/taxonomy", params={"version": "unknown"}).status_code == 404
    assert EvolutionStore(store.settings).load().version == active
    assert store.status()["pending_contents"] == 0
    with store.connection() as conn:
        snapshots = conn.execute("SELECT request FROM input_snapshots").fetchall()
    assert len(snapshots) == 3
    assert all(json.loads(row[0])["content"]["source_revision"] == "r1" for row in snapshots)
    restored = client.post("/v2/taxonomy/rollback", json={"version": "draft-0.2"})
    assert restored.status_code == 200 and restored.json()["paused"] == 1
    assert store.load().version == "draft-0.2"
    # Historical dynamic results remain valid after rollback.
    validation = client.post(
        "/v2/validate-analysis",
        json={
            "request": content(3).model_dump(mode="json"),
            "analysis": result.analysis.model_dump(mode="json"),
        },
    )
    assert validation.status_code == 200, validation.text
    assert validation.json()["taxonomy_status"] == "experimental_auto"
    assert store.load(active).version == active
    assert client.post("/v2/taxonomy/resume").json()["paused"] == 0
    assert client.post("/v2/taxonomy/rollback", json={"version": "unknown"}).status_code == 404


@pytest.mark.parametrize(
    "options,expected",
    [
        ({"approve": False}, "rejected"),
        ({"invalid_quote": True}, "failed"),
        ({"fail_proposal": True}, "failed"),
    ],
)
def test_rejection_and_expansion_errors_keep_original_result_no_retry(tmp_path, options, expected):
    client, store, calls = make_client(tmp_path, **options)
    for i in range(3):
        result = send(client, content(i))
    assert result["evolution"]["status"] == expected
    assert result["analysis"]["status"] == "out_of_taxonomy"
    assert store.load().version == "draft-0.2"
    before = len(calls)
    assert send(client, content(2))["evolution"]["status"] == "already_attempted"
    assert len(calls) == before + 2
    assert "secret provider message" not in json.dumps(store.status())


def test_replays_revisions_duplicate_text_and_single_creator_do_not_inflate_support(tmp_path):
    client, store, calls = make_client(tmp_path)
    for _ in range(3):
        send(client, content(0))
    assert store.status()["pending_contents"] == 1
    revised = content(0)
    revised.content.source_revision = "r2"
    send(client, revised)
    assert store.status()["pending_contents"] == 1
    for i in range(1, 5):
        item = content(i, creator="creator-0")
        item.content.text = content(0).content.text
        send(client, item)
    assert store.batch() == []  # Cross-post exact duplicate text is not independent support.
    for i in range(5, 8):
        send(client, content(i, creator="creator-0"))
    assert store.load().version == "draft-0.2"
    assert len(calls) == 22  # Only route/refine pairs, never proposal.


def test_synthetic_evidence_is_never_eligible(tmp_path):
    client, store, calls = make_client(tmp_path)
    for i in range(3):
        item = content(i)
        item.content.data_origin = "synthetic"
        send(client, item)
    assert store.status()["pending_contents"] == 0 and len(calls) == 6


def test_add_only_guards_and_stale_activation(tmp_path):
    client, store, _ = make_client(tmp_path, approve=False)
    for i in range(3):
        send(client, content(i))
    batch = store.batch()
    tree = store.load()
    proposal = NodeProposal(
        parent_id="technology",
        slug="experimental_topic",
        name="Chủ đề thử nghiệm mới",
        definition="Một định nghĩa thử nghiệm có đủ độ dài tối thiểu.",
        novelty="Chủ đề mới chưa có trong cây thử nghiệm.",
        evidence=[
            {"content_key": r["content_key"], "quote": json.loads(r["blocks"])[0]["text"]}
            for r in batch
        ],
    )
    for change in [
        {"parent_id": "missing"},
        {"parent_id": tree.root},
        {"name": "Công nghệ"},
        {"slug": "devices"},
        {"parent_id": "beauty.skincare.cleansing.makeup_removal"},
    ]:
        modified = proposal.model_copy(update=change)
        with pytest.raises(ValueError):
            store.validate_proposal(tree, modified, batch)
    modified = copy.deepcopy(proposal)
    modified.evidence[1] = modified.evidence[0]
    with pytest.raises(ValueError):
        store.validate_proposal(tree, modified, batch)
    with taxonomy_scope(store.load):
        from kol.taxonomy_evolution import ReviewDecision

        review = ReviewDecision(approve=True, reason="Chấp nhận trong kiểm tra giả lập.")
        store.rollback(tree.version)
        assert (
            store.activate(tree, proposal, batch, "mock", "mock", review)["status"]
            == "stale_or_paused"
        )
        store.resume()
        revised = content(0)
        revised.content.text = "Nội dung mới đã thay thế bản cũ, không còn bằng chứng."
        send(client, revised)
        assert (
            store.activate(tree, proposal, batch, "mock", "mock", review)["status"]
            == "stale_evidence"
        )


def test_scope_is_request_local_and_disabled_mode_has_no_writes(tmp_path):
    client, store, _ = make_client(tmp_path)
    with taxonomy_scope(store.load):
        assert load_taxonomy("draft-0.2").version == "draft-0.2"
    with pytest.raises(ValueError):
        load_taxonomy("unknown")
    path = tmp_path / "disabled" / "state.db"
    app = create_app(evolution_settings=EvolutionSettings(enabled=False, path=path))
    assert TestClient(app).get("/v2/capabilities").json()["taxonomy_evolution"]["enabled"] is False
    assert not path.exists()


def seed(store, items):
    for item in items:
        store.observe(item, SimpleNamespace(analysis=SimpleNamespace(status="out_of_taxonomy")))


def test_concurrent_process_reservation_prevents_duplicate_expansion_calls(tmp_path):
    settings = EvolutionSettings(enabled=True, path=tmp_path / "state.db")
    first, second = EvolutionStore(settings), EvolutionStore(settings)
    seed(first, [content(i) for i in range(3)])
    started, release = Event(), Event()

    def structured(*args):
        started.set()
        assert release.wait(5)
        return ProposalDecision(proposal=None), "model@digest"

    backend = SimpleNamespace(settings=OllamaSettings(), structured=structured)
    with ThreadPoolExecutor(max_workers=1) as pool:
        running = pool.submit(first.evolve, backend)
        try:
            assert started.wait(5)
            assert second.evolve(backend)["status"] == "already_attempted"
        finally:
            release.set()
        assert running.result(5)["status"] == "no_proposal"
    assert len(first.status()["history"]) == 1


def test_evidence_budget_and_paused_restart(tmp_path):
    settings = EvolutionSettings(enabled=True, path=tmp_path / "state.db", max_evidence_bytes=100)
    store = EvolutionStore(settings)
    seed(store, [content(i) for i in range(3)])
    assert store.batch() == []  # Three complete text blocks do not fit; no silent truncation.
    long_item = content(10)
    long_item.content.text = "x" * 101
    seed(store, [long_item])
    assert store.status()["pending_contents"] == 3
    store.rollback("draft-0.2")
    restored = EvolutionStore(settings)
    assert restored.status()["paused"] == 1 and restored.batch() == []


def test_activated_support_cannot_be_reused_and_node_budget_prevents_model_calls(tmp_path):
    client, store, _ = make_client(tmp_path)
    for i in range(3):
        send(client, content(i))
    seed(store, [content(i) for i in range(3)])
    assert store.status()["pending_contents"] == 0
    store.observe(content(0), SimpleNamespace(analysis=SimpleNamespace(status="classified")))
    seed(store, [content(0)])
    assert store.status()["pending_contents"] == 0
    limited = EvolutionStore(
        EvolutionSettings(enabled=True, path=store.settings.path, max_new_nodes=1)
    )
    seed(limited, [content(i) for i in range(10, 13)])

    def unexpected(*args):
        pytest.fail("Node budget must be checked before a model call")

    assert limited.evolve(SimpleNamespace(structured=unexpected))["status"] == "node_budget_reached"
