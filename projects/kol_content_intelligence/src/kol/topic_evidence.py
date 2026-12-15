"""Check source-bound citations and independent topic paths, without keyword rules."""

import unicodedata

POLICY = "hierarchical-source-evidence-v2"
MAX_ROOTS = 3


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def sources_for(prepared, include_images):
    sources = [
        {
            "source_id": f"t{index}",
            "modality": block.field if block.field in ("ocr", "transcript") else "text",
            "field": block.field,
            "text": block.text,
        }
        for index, block in enumerate(prepared.text_blocks)
    ]
    if include_images:
        sources.extend(
            {"source_id": f"i{index}", "modality": "image", "role": asset.role}
            for index, asset in enumerate(prepared.images)
        )
    return sources


def path_for(tree, terminal):
    path = []
    while terminal != tree.root:
        path.insert(0, terminal)
        terminal = tree.nodes[terminal]["parent_id"]
    return path


def supported_decision(decision, tree, allowed, sources, modalities):
    if (decision.status == "classified") != bool(decision.terminal_nodes):
        raise ValueError("Only classified results have terminal nodes")
    if len(set(decision.used_modalities)) != len(decision.used_modalities) or not set(
        decision.used_modalities
    ) <= set(modalities):
        raise ValueError("Invalid model modalities")
    if decision.status == "classified" and not decision.used_modalities:
        raise ValueError("Classification must identify its used modalities")
    if any(node not in allowed for node in decision.terminal_nodes):
        raise ValueError("Model selected a node outside the supplied subtree")
    raw = set(decision.terminal_nodes)
    paths = {tuple(path_for(tree, node)) for node in raw}
    paths = sorted(p for p in paths if not any(p != q and q[: len(p)] == p for q in paths))
    terminals = {path[-1] for path in paths}
    lookup = {source["source_id"]: source for source in sources}
    verified, issues = [], []
    for citation in decision.evidence:
        if citation.node not in raw:
            raise ValueError("Evidence refers to a node not selected by the model")
        if citation.node not in terminals:
            continue  # A retained child already includes its redundant ancestor.
        source = lookup.get(citation.source_id)
        quote = normalized(citation.quote)
        if source is None or source["modality"] not in decision.used_modalities:
            issues.append("evidence_source_unavailable")
            continue
        visual = source["modality"] == "image"
        if len(quote) < 3 or (not visual and quote not in normalized(source["text"])):
            issues.append("evidence_quote_not_in_source")
            continue
        verified.append(
            {
                **citation.model_dump(),
                "modality": source["modality"],
                "check": "model_visual_description" if visual else "exact_source_span",
            }
        )
    if terminals - {item["node"] for item in verified}:
        issues.append("topic_without_evidence")
    # One broad sentence/visual observation cannot justify a sweep of sibling labels.
    owners = {}
    for item in verified:
        key = item["source_id"], normalized(item["quote"])
        if key in owners and owners[key] != item["node"]:
            issues.append("shared_evidence_for_independent_topics")
        owners[key] = item["node"]
    used = sorted({item["modality"] for item in verified})
    return [list(path) for path in paths], verified, sorted(set(issues)), used
