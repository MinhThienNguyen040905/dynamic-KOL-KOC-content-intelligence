import json
import os

import pytest

from kol.autotrain import select_creators, valid_creator
from kol.source_pool import social_candidates, source_platform


def tiktok(handle="example"):
    return {
        "url": f"https://www.tiktok.com/@{handle}",
        "topic": "unranked",
        "evidence_url": f"https://www.tiktok.com/@{handle}/video/123456789",
        "evidence_title": "Observed public post",
        "display_name": handle,
    }


@pytest.mark.parametrize(
    "url",
    [
        "https://tiktok.com.evil/@example",
        "http://tiktok.com/@example",
        "https://user:password@tiktok.com/@example",
        "https://tiktok.com:bad/@example",
    ],
)
def test_profile_rejects_spoofed_or_credential_urls(url):
    assert source_platform(url) is None
    assert not valid_creator({**tiktok(), "url": url})


def test_creator_evidence_must_match_account_and_valid_platform():
    assert valid_creator(tiktok())
    assert not valid_creator({**tiktok(), "evidence_url": tiktok("different")["evidence_url"]})
    assert not valid_creator({**tiktok(), "url": "https://www.tiktok.com/@example?token=x"})
    assert select_creators([tiktok()], [], {"https://tiktok.com/@EXAMPLE/"}, 1) == []


def test_platform_diversity_precedes_fill_by_topics():
    youtube = {
        "url": "https://www.youtube.com/channel/UC" + "1" * 22,
        "creator_id": "UC" + "1" * 22,
        "topic": "health",
        "display_name": "Creator",
        "evidence_url": "https://www.youtube.com/watch?v=abcdefghijk",
        "evidence_title": "Video",
    }
    facebook = {
        "url": "https://www.facebook.com/Creator",
        "topic": "travel",
        "evidence_url": "https://www.facebook.com/Creator/posts/123",
        "evidence_title": "Post",
    }
    chosen = select_creators(
        [youtube, facebook, tiktok()], [{"topic": "health"}], set(), 3, platform_diversity=True
    )
    assert {source_platform(c["url"]) for c in chosen} == {"youtube", "tiktok", "facebook"}


def test_pool_requires_configured_account_plus_observed_post_and_cools_down_instagram(tmp_path):
    tool = tmp_path / "tool"
    tool.mkdir()
    (tool / "sources.txt").write_text("https://www.tiktok.com/@example?lang=en")
    raw = tool / ".cache/drive/run/content.jsonl"
    raw.parent.mkdir(parents=True)
    raw.write_text(
        json.dumps({"source": "tiktok", "url": tiktok()["evidence_url"], "caption": "real text"})
        + "\n"
        + json.dumps(
            {
                "source": "tiktok",
                "url": tiktok("unconfigured")["evidence_url"],
                "caption": "real text",
            }
        )
    )
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "creators": [
                    {
                        "platform": "instagram",
                        "url": "https://www.instagram.com/example/",
                        "topic": "travel",
                        "evidence_title": "crosslink",
                        "evidence_kind": "public_cross_link",
                        "evidence_url": "https://www.youtube.com/channel/UC" + "1" * 22,
                    }
                ]
            }
        )
    )
    probe = tmp_path / "probes/day/instagram/manifest.json"
    probe.parent.mkdir(parents=True)
    probe.write_text('{"content_count":0}')
    os.utime(probe, (1000, 1000))
    candidates, diagnostics = social_candidates(
        tool, config, ["tiktok", "instagram"], tmp_path / "probes", now=1100
    )
    assert len(candidates) == 1 and candidates[0]["url"] == tiktok()["url"]
    assert diagnostics[0]["platform"] == "instagram"
    candidates, _ = social_candidates(
        tool, config, ["tiktok", "instagram"], tmp_path / "probes", now=100000
    )
    assert len(candidates) == 2


def test_social_pool_expands_from_actual_source_description_links(tmp_path):
    tool = tmp_path / "tool"
    config = tmp_path / "config.json"
    config.write_text('{"creators":[]}')
    history = tmp_path / "history"
    raw = history / "campaign/round-01/raw/source/content.jsonl"
    raw.parent.mkdir(parents=True)
    raw.write_text(
        json.dumps(
            {
                "source": "youtube",
                "url": "https://www.youtube.com/watch?v=abcdefghijk",
                "description": "Facebook: https://www.facebook.com/PublicCreator\nIG: https://www.instagram.com/publiccreator/\nInvalid: https://facebook.com.evil/steal",
            }
        )
    )
    candidates, _ = social_candidates(
        tool, config, ["facebook", "instagram"], project_history=history
    )
    assert {c["platform"] for c in candidates} == {"facebook", "instagram"}
    assert all(c["evidence_kind"] == "public_reference_link" for c in candidates)
