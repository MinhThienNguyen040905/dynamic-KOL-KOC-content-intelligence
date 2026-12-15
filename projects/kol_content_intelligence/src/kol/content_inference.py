"""Bounded chunk inference; fuse at original-content level without truncating evidence."""

from fastapi import HTTPException

from kol.multimodal import PreparationRequest, TopicAnalysis, digest, prepare
from kol.taxonomy import load_taxonomy


def split_text(text, budget):
    current = []
    size = 0
    for char in text:
        count = len(char.encode("utf-8"))
        if count > budget:
            raise ValueError("Text budget cannot fit one codepoint")
        if size + count > budget:
            yield "".join(current)
            current = []
            size = 0
        current.append(char)
        size += count
    if current:
        yield "".join(current)


def chunks(request, text_budget, image_budget=8, max_chunks=64):
    prepared = prepare(request)
    groups = []
    group = []
    used = 0
    for block in prepared.text_blocks:
        for part in split_text(block.text, text_budget):
            count = len(part.encode("utf-8"))
            if group and used + count > text_budget:
                groups.append(group)
                group = []
                used = 0
            group.append((block, part))
            used += count
    if group:
        groups.append(group)
    images = [i.media_id for i in prepared.images]
    image_groups = [images[i : i + image_budget] for i in range(0, len(images), image_budget)]
    count = max(len(groups), len(image_groups), 1)
    if count > max_chunks:
        raise HTTPException(
            413, "Content exceeds the configured chunk budget; nothing was truncated"
        )
    result = []
    for index in range(count):
        fields = {name: "" for name in ("title", "description", "caption", "text")}
        extractions = []
        for block, text in groups[index] if index < len(groups) else []:
            if block.field in fields:
                fields[block.field] += text
            else:
                original = next(
                    e
                    for e in request.extractions
                    if e.media_id == block.media_id and e.kind == block.field
                )
                extractions.append(original.model_copy(update={"text": text}))
        chosen = set(image_groups[index] if index < len(image_groups) else [])
        assets = [
            asset.model_copy(update={"status": "pending", "reason": "other_content_chunk"})
            if asset.kind == "image" and asset.status == "ready" and asset.media_id not in chosen
            else asset
            for asset in request.content.media
        ]
        # Keep media identities, source revision and source timestamps intact in each view.
        content = request.content.model_copy(update={**fields, "media": assets})
        result.append(PreparationRequest(content=content, extractions=extractions))
    return result


def infer_content(backend, request):
    from kol.ollama_service import InferenceResponse

    prepared = prepare(request)
    tree = load_taxonomy()
    if (
        sum(len(b.text.encode("utf-8")) for b in prepared.text_blocks)
        <= backend.settings.max_text_bytes
        and len(prepared.images) <= backend.settings.max_images
    ):
        return backend.infer(request)
    views = chunks(request, backend.settings.max_text_bytes, backend.settings.max_images)
    results = [backend.infer(view) for view in views]
    model_digests = {}
    for result in results:
        old = model_digests.setdefault(result.model, result.model_digest)
        if old != result.model_digest:
            raise HTTPException(502, "Model changed between chunks of the same content")
    statuses = {result.analysis.status for result in results}
    paths = {tuple(path) for result in results for path in result.analysis.topic_paths}
    paths = {
        path
        for path in paths
        if not any(path != other and other[: len(path)] == path for other in paths)
    }
    status = "classified" if paths else "insufficient_information"
    if "needs_review" in statuses or ("out_of_taxonomy" in statuses and paths):
        status = "needs_review"
        paths = set()
    elif not paths and statuses == {"out_of_taxonomy"}:
        status = "out_of_taxonomy"
    versions = sorted({r.analysis.model_version for r in results})
    analysis = TopicAnalysis(
        content_key=prepared.content_key,
        input_version=prepared.input_version,
        taxonomy_id=tree.taxonomy_id,
        taxonomy_version=tree.version,
        status=status,
        topic_paths=[list(path) for path in sorted(paths)],
        used_modalities=sorted({m for r in results for m in r.analysis.used_modalities}),
        model_version="content-chunks-v1/"
        + digest(
            {
                "models": versions,
                "text_budget": backend.settings.max_text_bytes,
                "image_budget": backend.settings.max_images,
                "policy": "union-no-redundant-parents",
            }
        ),
    )
    return InferenceResponse(
        analysis=analysis,
        model="+".join(sorted({r.model for r in results})),
        model_digest=results[0].model_digest
        if len({r.model_digest for r in results}) == 1
        else None,
        input_policy="text-image-v1"
        if any(r.input_policy == "text-image-v1" for r in results)
        else "text-only-v1",
        omitted_modalities=sorted({m for r in results for m in r.omitted_modalities}),
        taxonomy_status=tree.document["status"],
        processing_details={
            "policy": "content-chunks-v1",
            "chunks": [
                {
                    "input_version": r.analysis.input_version,
                    "model_version": r.analysis.model_version,
                    "status": r.analysis.status,
                    "topic_paths": r.analysis.topic_paths,
                    "used_modalities": r.analysis.used_modalities,
                    "processing_details": r.processing_details,
                }
                for r in results
            ],
        },
    )
