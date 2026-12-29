"""V2 contracts and deterministic preparation. No media download or model inference."""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from kol.models import Event, utcnow
from kol.taxonomy import load_taxonomy

Source = Literal["youtube", "tiktok", "facebook", "instagram", "synthetic"]
Availability = Literal["pending", "ready", "unavailable", "failed"]
Modality = Literal["text", "transcript", "image", "ocr"]


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MediaAsset(Contract):
    media_id: str = Field(min_length=1)
    kind: Literal["image", "video"]
    role: Literal["attachment", "thumbnail"] = "attachment"
    position: int = Field(default=0, ge=0)
    parent_media_id: str | None = None
    source_uri: str | None = None
    storage_uri: str | None = None
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    status: Availability = "pending"
    reason: str | None = None
    duration_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def valid_asset(self):
        if self.role == "thumbnail" and (self.kind != "image" or not self.parent_media_id):
            raise ValueError("A thumbnail must be an image linked to a video")
        if self.role == "attachment" and self.parent_media_id is not None:
            raise ValueError("Only thumbnails have a parent media asset")
        if self.status == "ready" and (not self.storage_uri or not self.sha256):
            raise ValueError("Ready media needs a storage URI and checksum")
        if self.status in ("unavailable", "failed") and not self.reason:
            raise ValueError("Missing/failed media needs a reason")
        return self


class ContentRecord(Contract):
    schema_version: Literal["2"] = "2"
    source: Source
    source_id: str = Field(min_length=1)
    creator_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    data_origin: Literal["collected", "synthetic"] = "collected"
    content_type: Literal["post", "video"]
    published_at: datetime
    observed_at: datetime = Field(default_factory=utcnow)
    title: str = ""
    description: str = ""
    caption: str = ""
    text: str = ""
    url: str = ""
    media: list[MediaAsset] = Field(default_factory=list)

    @field_validator("published_at", "observed_at")
    @classmethod
    def aware_timestamp(cls, value):
        return Event.aware_time(value)

    @model_validator(mode="after")
    def valid_content(self):
        by_id = {asset.media_id: asset for asset in self.media}
        if len(by_id) != len(self.media):
            raise ValueError("Media IDs must be unique within the content")
        attachments = [asset for asset in self.media if asset.role == "attachment"]
        if len({asset.position for asset in attachments}) != len(attachments):
            raise ValueError("Attachment positions must be unique")
        thumbnails = set()
        for asset in self.media:
            if asset.role == "thumbnail":
                parent = by_id.get(asset.parent_media_id)
                if parent is None or parent.kind != "video" or parent.role != "attachment":
                    raise ValueError("Thumbnail parent must be an attached video")
                if asset.parent_media_id in thumbnails:
                    raise ValueError("Select one representative thumbnail per video")
                thumbnails.add(asset.parent_media_id)
        if self.content_type == "video" and (
            len(attachments) != 1 or attachments[0].kind != "video"
        ):
            raise ValueError("Standalone video content must have one video attachment")
        if not attachments and not any(
            value.strip() for value in (self.title, self.description, self.caption, self.text)
        ):
            raise ValueError("Content needs source text or at least one attachment")
        return self

    @property
    def content_key(self):
        return digest({"source": self.source, "source_id": self.source_id})


class ExtractedText(Contract):
    media_id: str = Field(min_length=1)
    kind: Literal["transcript", "ocr"]
    status: Availability
    text: str = ""
    provider: str | None = None
    model_version: str | None = None
    input_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    language: str | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def valid_extraction(self):
        if self.status == "ready" and not (
            self.provider and self.model_version and self.input_sha256
        ):
            raise ValueError("Ready extraction needs provider, model version and input checksum")
        if self.status != "ready" and self.text:
            raise ValueError("Only ready extraction may carry text")
        if self.status in ("failed", "unavailable") and not self.reason:
            raise ValueError("Missing/failed extraction needs a reason")
        return self


class PreparationRequest(Contract):
    content: ContentRecord
    extractions: list[ExtractedText] = Field(default_factory=list)

    @model_validator(mode="after")
    def valid_extractions(self):
        media = {asset.media_id: asset for asset in self.content.media}
        seen = set()
        for extraction in self.extractions:
            asset = media.get(extraction.media_id)
            if asset is None:
                raise ValueError("Extraction refers to unknown media")
            if (extraction.kind == "transcript") != (asset.kind == "video"):
                raise ValueError("Transcript requires video; OCR requires image")
            key = (extraction.media_id, extraction.kind)
            if key in seen:
                raise ValueError("Use one current extraction per media/kind")
            seen.add(key)
            if asset.sha256 and extraction.status == "ready":
                if asset.sha256 != extraction.input_sha256:
                    raise ValueError("Extraction checksum does not match its media")
        return self


class TextBlock(Contract):
    field: Literal["title", "description", "caption", "text", "transcript", "ocr"]
    text: str
    media_id: str | None = None


class ImageInput(Contract):
    media_id: str
    role: Literal["attachment", "thumbnail"]
    parent_media_id: str | None = None
    storage_uri: str
    sha256: str


class ModalityState(Contract):
    modality: Modality
    media_id: str
    status: Availability
    reason: str | None = None


class PreparedInput(Contract):
    schema_version: Literal["2"] = "2"
    content_key: str
    source: Source
    source_id: str
    source_revision: str
    input_version: str
    text_blocks: list[TextBlock]
    images: list[ImageInput]
    available_modalities: list[Modality]
    modality_states: list[ModalityState]
    extractors: list[ExtractedText]


def prepare(request: PreparationRequest) -> PreparedInput:
    content = request.content
    blocks = [
        TextBlock(field=field, text=value)
        for field in ("title", "description", "caption", "text")
        if (value := getattr(content, field)).strip()
    ]
    images, states = [], []
    available = {"text"} if blocks else set()
    extracts = {(e.media_id, e.kind): e for e in request.extractions}
    for asset in sorted(content.media, key=lambda item: (item.position, item.media_id)):
        if asset.kind == "image":
            states.append(
                ModalityState(
                    modality="image",
                    media_id=asset.media_id,
                    status=asset.status,
                    reason=asset.reason,
                )
            )
            if asset.status == "ready":
                images.append(
                    ImageInput(
                        media_id=asset.media_id,
                        role=asset.role,
                        parent_media_id=asset.parent_media_id,
                        storage_uri=asset.storage_uri,
                        sha256=asset.sha256,
                    )
                )
                available.add("image")
        kind = "transcript" if asset.kind == "video" else "ocr"
        extraction = extracts.get((asset.media_id, kind))
        states.append(
            ModalityState(
                modality=kind,
                media_id=asset.media_id,
                status=extraction.status if extraction else "pending",
                reason=extraction.reason if extraction else "not_processed",
            )
        )
        if extraction and extraction.status == "ready" and extraction.text.strip():
            blocks.append(TextBlock(field=kind, text=extraction.text, media_id=asset.media_id))
            available.add(kind)
        if asset.kind == "video" and not any(
            item.role == "thumbnail" and item.parent_media_id == asset.media_id
            for item in content.media
        ):
            states.append(
                ModalityState(
                    modality="image",
                    media_id=asset.media_id,
                    status="unavailable",
                    reason="thumbnail_not_provided",
                )
            )
    extractions = sorted(request.extractions, key=lambda item: (item.media_id, item.kind))
    data = {
        "content_key": content.content_key,
        "source": content.source,
        "source_id": content.source_id,
        "source_revision": content.source_revision,
        "text_blocks": [block.model_dump() for block in blocks],
        "images": [image.model_dump() for image in images],
        "available_modalities": sorted(available),
        "modality_states": [state.model_dump() for state in states],
        "extractors": [extraction.model_dump() for extraction in extractions],
    }
    return PreparedInput(input_version=digest(data), **data)


class TopicAnalysis(Contract):
    schema_version: Literal["2"] = "2"
    content_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    input_version: str = Field(pattern=r"^[a-f0-9]{64}$")
    model_version: str = Field(min_length=1)
    taxonomy_id: str
    taxonomy_version: str
    status: Literal["classified", "insufficient_information", "out_of_taxonomy", "needs_review"]
    topic_paths: list[list[str]] = Field(default_factory=list)
    used_modalities: list[Modality] = Field(default_factory=list)
    processed_at: datetime = Field(default_factory=utcnow)

    @field_validator("processed_at")
    @classmethod
    def aware_processed_at(cls, value):
        return Event.aware_time(value)

    @model_validator(mode="after")
    def valid_analysis(self, info: ValidationInfo):
        if (self.status == "classified") != bool(self.topic_paths):
            raise ValueError("Only classified results carry nonempty topic paths")
        if len(set(self.used_modalities)) != len(self.used_modalities):
            raise ValueError("Used modalities must be unique")
        if (
            self.status == "classified"
            and not self.used_modalities
            and not (info.context or {}).get("manual_review")
        ):
            raise ValueError("Classification must identify its used modalities")
        taxonomy = load_taxonomy(self.taxonomy_version)
        if (self.taxonomy_id, self.taxonomy_version) != (taxonomy.taxonomy_id, taxonomy.version):
            raise ValueError("Unknown taxonomy ID/version")
        taxonomy.validate_paths(self.topic_paths)
        return self


class AnalysisValidationRequest(Contract):
    request: PreparationRequest
    analysis: TopicAnalysis

    @model_validator(mode="after")
    def result_matches_input(self):
        prepared = prepare(self.request)
        if (self.analysis.content_key, self.analysis.input_version) != (
            prepared.content_key,
            prepared.input_version,
        ):
            raise ValueError("Analysis does not match this content/input version")
        if not set(self.analysis.used_modalities) <= set(prepared.available_modalities):
            raise ValueError("Analysis claims a modality unavailable in this input")
        return self


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="PreparationRequest JSONL")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    requests = [
        PreparationRequest.model_validate_json(line)
        for line in args.file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    prepared = [prepare(request) for request in requests]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        for item in prepared:
            output.write(item.model_dump_json() + "\n")
    print(f"Prepared {len(prepared)} content records; no inference performed")


if __name__ == "__main__":
    main()
