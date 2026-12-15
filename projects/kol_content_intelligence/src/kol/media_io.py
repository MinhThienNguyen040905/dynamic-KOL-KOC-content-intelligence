"""Checksum-verified local/Drive media; bounded downloads, no arbitrary URL fetch."""

import hashlib
import io
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from kol.media_guard import uses_media


def checksum(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def local_path(uri, root, *, allow_archive=True):
    parsed = urlsplit(uri)
    if (
        parsed.scheme != "file"
        or parsed.netloc not in ("", "localhost")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Expected local file URI")
    # Resolve old host URIs at the filesystem boundary. Stored input/provenance stays intact.
    mapping_file = os.getenv("MEDIA_PATH_MAP_FILE")
    if mapping_file:
        mappings = json.loads(Path(mapping_file).read_text(encoding="utf-8"))
        for source, target in sorted(mappings.items(), key=lambda item: -len(item[0])):
            prefix = source.rstrip("/")
            if uri == prefix or uri.startswith(prefix + "/"):
                mapped = urlsplit(target.rstrip("/") + uri[len(prefix) :])
                if (
                    mapped.scheme != "file"
                    or mapped.netloc not in ("", "localhost")
                    or mapped.query
                    or mapped.fragment
                ):
                    raise ValueError("Expected local file URI in media path mapping")
                parsed = mapped
                break
    path = Path(url2pathname(parsed.path)).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError("Media outside configured root")
    if allow_archive and not path.exists() and os.getenv("MEDIA_ARCHIVE_ROOT"):
        archived = archive_path(path, root)
        if archived.is_file():
            return archived
    return path


def archive_path(path, root):
    root = Path(root).resolve()
    archive = Path(os.environ["MEDIA_ARCHIVE_ROOT"]).resolve()
    if archive.is_relative_to(root) or root.is_relative_to(archive):
        raise ValueError("Archive and raw roots must be separate")
    target = (archive / Path(path).resolve().relative_to(root)).resolve()
    if not target.is_relative_to(archive):
        raise ValueError("Archive path outside configured root")
    return target


@uses_media
def read_media(uri, expected, root, max_bytes):
    path = local_path(uri, root)
    with path.open("rb") as stream:
        data = stream.read(max_bytes + 1)
    if not data or len(data) > max_bytes:
        raise ValueError("Media empty or above configured limit")
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Media checksum mismatch")
    return data


def image_bytes(uri, expected, root):
    from PIL import Image, ImageOps

    data = read_media(uri, expected, root, 8_000_000)
    with Image.open(io.BytesIO(data)) as source:
        if source.width * source.height > 32_000_000 or source.format not in (
            "JPEG",
            "PNG",
            "WEBP",
        ):
            raise ValueError("Image format or pixel count exceeds policy")
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((1024, 1024))
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=90)
        return output.getvalue()


class DriveReader:
    def __init__(self, config_path=None):
        config_path = Path(config_path or os.environ["DRIVE_CONFIG_PATH"]).resolve()
        config = json.loads(config_path.read_text(encoding="utf-8"))
        token = Path(config["token_path"])
        if not token.is_absolute():
            token = config_path.parent.parent / token
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        credentials = Credentials.from_authorized_user_file(
            str(token), ["https://www.googleapis.com/auth/drive.file"]
        )
        if not credentials.valid:
            if not credentials.expired or not credentials.refresh_token:
                raise ValueError("Drive login required")
            credentials.refresh(Request())
            token.write_text(credentials.to_json(), encoding="utf-8")
        self.root_id = self.file_id(config["root_folder_id"])
        self.service = build("drive", "v3", credentials=credentials, cache_discovery=False)

    @staticmethod
    def file_id(value):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
            raise ValueError("Invalid Drive ID")
        return value

    def metadata(self, file_id):
        return (
            self.service.files()
            .get(
                fileId=self.file_id(file_id),
                fields="id,name,size,mimeType,sha256Checksum,trashed,parents",
                supportsAllDrives=True,
            )
            .execute(num_retries=0)
        )

    def children(self, parent):
        token = None
        rows = []
        while True:
            response = (
                self.service.files()
                .list(
                    q=f"'{self.file_id(parent)}' in parents and trashed=false",
                    fields="nextPageToken,files(id,name,mimeType,size,sha256Checksum)",
                    pageSize=100,
                    pageToken=token,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                )
                .execute(num_retries=0)
            )
            rows.extend(response.get("files", []))
            token = response.get("nextPageToken")
            if not token:
                return rows

    def download(self, file_id, target, max_bytes, expected=None):
        from googleapiclient.http import MediaIoBaseDownload

        meta = self.metadata(file_id)
        size = int(meta.get("size", 0))
        expected = expected or meta.get("sha256Checksum")
        if meta.get("trashed") or not expected or size < 1 or size > max_bytes:
            raise ValueError("Drive media missing or exceeds download budget")
        if meta.get("sha256Checksum") != expected:
            raise ValueError("Drive metadata checksum mismatch")
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.stat().st_size == size and checksum(target) == expected:
                return meta
            raise ValueError("Existing local artifact has different bytes")
        temporary = target.with_suffix(target.suffix + ".part")
        # A partial transfer is replaced only at its own staging path, never raw data.
        try:
            with temporary.open("wb") as stream:
                request = self.service.files().get_media(
                    fileId=self.file_id(file_id), supportsAllDrives=True
                )
                download = MediaIoBaseDownload(
                    stream, request, chunksize=min(1024 * 1024, max_bytes)
                )
                done = False
                while not done:
                    _, done = download.next_chunk(num_retries=0)
                    if stream.tell() > max_bytes:
                        raise ValueError("Drive transfer exceeded download budget")
            if temporary.stat().st_size != size or checksum(temporary) != expected:
                raise ValueError("Drive downloaded bytes mismatch")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        return meta

    def materialize(self, asset, root, max_bytes):
        uri = asset.storage_uri or asset.source_uri or ""
        if not uri.startswith("drive://"):
            read_media(uri, asset.sha256, root, max_bytes)
            return asset
        file_id = self.file_id(uri[8:])
        meta = self.metadata(file_id)
        parents = list(meta.get("parents", []))
        visited = set()
        inside = False
        for _ in range(16):
            if self.root_id in parents:
                inside = True
                break
            if not parents:
                break
            parent = parents.pop()
            if parent in visited:
                continue
            visited.add(parent)
            parents.extend(self.metadata(parent).get("parents", []))
        if not inside:
            raise ValueError("Drive asset is outside the configured crawler root")
        suffix = {
            "video/mp4": ".mp4",
            "video/webm": ".webm",
            "video/mpeg": ".mpeg",
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
        }.get(meta["mimeType"])
        if suffix is None:
            raise ValueError("Unsupported Drive media type")
        target = Path(root).resolve() / "drive" / f"{asset.sha256}{suffix}"
        self.download(file_id, target, max_bytes, asset.sha256)
        return asset.model_copy(
            update={"storage_uri": target.as_uri(), "status": "ready", "reason": None}
        )
