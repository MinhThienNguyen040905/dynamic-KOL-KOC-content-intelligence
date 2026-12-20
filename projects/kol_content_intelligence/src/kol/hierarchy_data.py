"""Project observed annotation paths onto a frozen broad corpus without changing splits."""

import json
from collections import Counter

from kol.multimodal import digest
from kol.phobert_colab import sha256, write_json
from kol.taxonomy import load_taxonomy
from kol.training_data import normalize_text, training_rows

POLICY = "hierarchical-text-evidence-projection-v1"


def descendants(tree, parent):
    result = set()
    for node in tree.nodes:
        current = tree.nodes[node]["parent_id"]
        while current is not None:
            if current == parent:
                result.add(node)
                break
            current = tree.nodes[current]["parent_id"]
    return result


def project(row, proposal, tree):
    analysis = proposal["result"]["analysis"]
    paths = analysis["topic_paths"]
    tree.validate_paths(paths)
    if sorted({p[0] for p in paths}) != row["labels"]:
        raise ValueError("Detailed annotation changes the frozen broad labels")
    positives, unknown = set(row["labels"]), set()
    evidence = proposal["result"].get("processing_details", {}).get("evidence", [])
    text_nodes = {
        e["node"]
        for e in evidence
        if e.get("modality") == "text"
        and e.get("check") == "exact_source_span"
        and normalize_text(e.get("quote", ""))
        and normalize_text(e["quote"]) in row["text"]
    }
    image_used = "image" in analysis["used_modalities"]
    for path in paths:
        if not image_used:
            positives.update(path)
            unknown.update(descendants(tree, path[-1]))
        else:
            trusted_depth = max(
                (i + 1 for i, node in enumerate(path) if node in text_nodes), default=1
            )
            positives.update(path[:trusted_depth])
            unknown.update(descendants(tree, path[trusted_depth - 1]))
    # Known text-positive nodes remain known even when a different image-supported path
    # makes the rest of the same broad subtree ambiguous.
    unknown -= positives
    return {
        **row,
        "topic_paths": paths,
        "positive_nodes": sorted(positives),
        "unknown_nodes": sorted(unknown),
        "detail_has_text_evidence": any(tree.nodes[n]["depth"] > 1 for n in positives),
    }


def build(broad_dataset, proposals_file, output):
    if output.exists():
        raise ValueError("Use a new immutable hierarchical dataset")
    manifest = json.loads((broad_dataset / "manifest.json").read_text(encoding="utf8"))
    tree = load_taxonomy(manifest["taxonomy_version"])
    if digest(tree.document) != manifest["taxonomy_checksum"]:
        raise ValueError("Taxonomy snapshot differs from frozen broad dataset")
    broad = [
        json.loads(line)
        for line in (broad_dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    # Reconstruct exactly the same input features and broad labels from source proposals.
    reconstructed, _ = training_rows(proposals_file, tree)
    views = {r["content_key"]: r for r in reconstructed}
    proposals = {}
    for line in proposals_file.read_text(encoding="utf8").splitlines():
        proposal = json.loads(line)
        analysis = proposal["result"]["analysis"]
        if analysis["status"] != "classified":
            continue
        key = analysis["content_key"]
        if (
            key in proposals
            and proposals[key]["result"]["analysis"]["topic_paths"] != analysis["topic_paths"]
        ):
            raise ValueError("Conflicting detailed proposals for one content")
        proposals[key] = proposal
    rows = []
    for row in broad:
        key = row["content_key"]
        if key not in proposals or key not in views:
            raise ValueError("Missing canonical annotation; no invented child labels")
        if any(
            row[k] != views[key][k] for k in ("text", "text_digest", "labels", "source_revision")
        ):
            raise ValueError("Canonical content changed during hierarchy projection")
        rows.append(project(row, proposals[key], tree))
    output.mkdir(parents=True)
    (output / "dataset.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8"
    )
    report = {
        "version": POLICY,
        "taxonomy_id": tree.taxonomy_id,
        "taxonomy_version": tree.version,
        "taxonomy_checksum": manifest["taxonomy_checksum"],
        "labels": sorted(set(tree.nodes) - {tree.root}),
        "broad_dataset_digest": manifest["dataset_digest"],
        "source_sha256": sha256(proposals_file),
        "dataset_digest": digest(rows),
        "label_quality": "AI weak supervision; image-only child evidence masked",
        "splits": {
            s: {
                "count": sum(r["split"] == s for r in rows),
                "text_detail_count": sum(
                    r["split"] == s and r["detail_has_text_evidence"] for r in rows
                ),
                "positives": dict(
                    Counter(n for r in rows if r["split"] == s for n in r["positive_nodes"])
                ),
            }
            for s in ("train", "dev", "test")
        },
    }
    write_json(output / "manifest.json", report)
    write_json(output / "taxonomy.json", tree.document)
    return report
