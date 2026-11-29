"""Tool-local configuration without displaying or exporting secrets."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, model_validator

TOOL_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = TOOL_ROOT.parents[1]


def read_env(path):
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, separator, value = line.strip().partition("=")
            if not separator or name.startswith("#"):
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[name.strip()] = value
    return values


@dataclass(frozen=True)
class Settings:
    tool_root: Path
    youtube_api_key: str = field(default="", repr=False)
    provider: str = "unconfigured"
    model: str = ""
    api_base_url: str = field(default="", repr=False)
    model_api_key: str = field(default="", repr=False)

    @classmethod
    def load(cls, tool_root=TOOL_ROOT, repo_root=REPO_ROOT):
        local = read_env(Path(tool_root) / ".env")

        def value(name, default=""):
            return os.environ.get(name, local.get(name, default)).strip()

        youtube = value("YOUTUBE_API_KEY")
        if not youtube and "YOUTUBE_API_KEY" not in os.environ:
            youtube = read_env(Path(repo_root) / ".env").get("YOUTUBE_API_KEY", "").strip()
        return cls(
            tool_root=Path(tool_root),
            youtube_api_key=youtube,
            provider=value("LABELER_PROVIDER", "unconfigured"),
            model=value("LABELER_MODEL"),
            api_base_url=value("LABELER_API_BASE_URL"),
            model_api_key=value("LABELER_API_KEY"),
        )


class SourceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform: Literal["youtube", "tiktok", "facebook", "instagram"]
    target: str = Field(min_length=1)
    enabled: bool = False
    limit: int = Field(default=5, ge=1, le=200)

    @model_validator(mode="after")
    def validate_target(self):
        if self.platform != "youtube":
            return self
        target = self.target.strip()
        if target.startswith(("https://", "http://")):
            parsed = urlparse(target)
            if parsed.hostname not in ("youtube.com", "www.youtube.com", "m.youtube.com"):
                raise ValueError("YouTube target must use a youtube.com URL")
            parts = parsed.path.strip("/").split("/")
            if parts[0].startswith("@"):
                target = parts[0]
            elif len(parts) >= 2 and parts[0] == "channel":
                target = parts[1]
            else:
                raise ValueError("Use a channel URL, channel ID or @handle")
        if not target.startswith(("@", "UC")) or "/" in target or any(c.isspace() for c in target):
            raise ValueError("Use a YouTube channel ID or @handle")
        self.target = target
        return self


class SourcesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sources: list[SourceSpec] = Field(min_length=1)


def load_sources(path):
    return SourcesConfig.model_validate_json(Path(path).read_text(encoding="utf-8"))
