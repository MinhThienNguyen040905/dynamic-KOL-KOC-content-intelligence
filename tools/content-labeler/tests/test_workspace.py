import json

import pytest

from content_labeler.config import Settings, SourcesConfig, SourceSpec
from content_labeler.providers import get_provider
from content_labeler.workflow import collect, demo, prepare_run, read_requests


def test_tool_env_precedence_and_secrets_not_in_repr(tmp_path, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("LABELER_API_KEY", raising=False)
    tool = tmp_path / "tool"
    repo = tmp_path / "repo"
    tool.mkdir()
    repo.mkdir()
    (repo / ".env").write_text("YOUTUBE_API_KEY=repository-secret\n", encoding="utf-8")
    (tool / ".env").write_text(
        'YOUTUBE_API_KEY=\nLABELER_API_KEY="model-secret"\n', encoding="utf-8"
    )
    settings = Settings.load(tool, repo)
    assert settings.youtube_api_key == "repository-secret"
    assert settings.model_api_key == "model-secret"
    assert "repository-secret" not in repr(settings) and "model-secret" not in repr(settings)
    monkeypatch.setenv("YOUTUBE_API_KEY", "process-secret")
    assert Settings.load(tool, repo).youtube_api_key == "process-secret"
    monkeypatch.setenv("YOUTUBE_API_KEY", "")
    assert Settings.load(tool, repo).youtube_api_key == ""


@pytest.mark.parametrize(
    "target",
    [
        "https://www.youtube.com/@realvatvostudio/videos",
        "@realvatvostudio",
    ],
)
def test_youtube_target_normalization(target):
    source = SourceSpec(platform="youtube", target=target)
    assert source.target == "@realvatvostudio"


def test_demo_prepares_unlabeled_records_without_network(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Offline demo must not create a network client")

    monkeypatch.setattr("httpx.Client", forbidden)
    run, manifest = demo(Settings(tool_root=tmp_path))
    assert manifest["content_count"] == 6
    assert manifest["model_calls"] == manifest["labels_proposed"] == 0
    queue = [
        json.loads(line)
        for line in (run / "review_queue.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert all(
        row["proposed_analysis"] is None and row["review_status"] == "unreviewed" for row in queue
    )
    assert len(list((run / "prompts").glob("*.json"))) == 6
    bundle = json.loads(next((run / "prompts").glob("*.json")).read_text(encoding="utf-8"))
    assert bundle["taxonomy_status"] == "draft"
    assert "creator_id" not in bundle["input"]


def test_unsupported_platform_fails_before_any_collection(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Preflight must reject unsupported enabled collectors")

    monkeypatch.setattr("content_labeler.workflow.COLLECTORS", {"youtube": forbidden})
    config = SourcesConfig(
        sources=[
            SourceSpec(platform="youtube", target="@example", enabled=True),
            SourceSpec(platform="tiktok", target="@example", enabled=True),
        ]
    )
    with pytest.raises(ValueError, match="not implemented"):
        collect(Settings(tool_root=tmp_path, youtube_api_key="secret"), config)
    assert not (tmp_path / "data").exists()


def test_collector_failure_keeps_other_sources_and_redacts_exception(tmp_path, monkeypatch):
    source_run, _ = demo(Settings(tool_root=tmp_path / "fixtures"))
    requests = read_requests(source_run / "content.jsonl")[:1]

    def fake(source, settings, run_id):
        if source.target == "@broken":
            raise RuntimeError("secret-key-in-error")
        return requests, {"platform": "youtube", "collected": 1}

    monkeypatch.setattr("content_labeler.workflow.COLLECTORS", {"youtube": fake})
    config = SourcesConfig(
        sources=[
            SourceSpec(platform="youtube", target="@broken", enabled=True),
            SourceSpec(platform="youtube", target="@works", enabled=True),
        ]
    )
    run, manifest = collect(
        Settings(tool_root=tmp_path / "workspace", youtube_api_key="secret"), config
    )
    assert manifest["status"] == "prepared_with_source_errors"
    assert manifest["content_count"] == 1 and len(manifest["source_errors"]) == 1
    assert "secret-key-in-error" not in (run / "manifest.json").read_text(encoding="utf-8")


def test_all_sources_failing_is_not_reported_as_prepared(tmp_path, monkeypatch):
    def fake(*args, **kwargs):
        raise RuntimeError("private response")

    monkeypatch.setattr("content_labeler.workflow.COLLECTORS", {"youtube": fake})
    config = SourcesConfig(sources=[SourceSpec(platform="youtube", target="@bad", enabled=True)])
    run, manifest = collect(Settings(tool_root=tmp_path, youtube_api_key="secret"), config)
    assert manifest["status"] == "collection_failed" and manifest["content_count"] == 0
    assert not (run / "review_queue.jsonl").exists()


def test_duplicate_input_is_one_queue_entry_and_new_revision_is_rejected(tmp_path):
    fixture_run, _ = demo(Settings(tool_root=tmp_path / "fixtures"))
    request = read_requests(fixture_run / "content.jsonl")[0]
    _, manifest = prepare_run(Settings(tool_root=tmp_path), [request, request])
    assert manifest["content_count"] == 1
    changed = request.model_copy(deep=True)
    changed.content.title = "Different source text"
    with pytest.raises(ValueError, match="revisions"):
        prepare_run(Settings(tool_root=tmp_path), [request, changed])


def test_unconfigured_model_does_not_silently_generate_labels(tmp_path):
    with pytest.raises(ValueError, match="No model request was sent"):
        get_provider(Settings(tool_root=tmp_path, model_api_key="some-key"))
