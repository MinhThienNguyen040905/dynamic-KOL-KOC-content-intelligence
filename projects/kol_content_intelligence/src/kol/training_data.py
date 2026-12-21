"""Versioned, text-only weak supervision datasets for an experimental broad classifier."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from kol.multimodal import PreparationRequest, digest, prepare
from kol.taxonomy import load_taxonomy


def normalize_text(text):
    text = re.sub(r"https?://\S+|(?<!\w)@\w+", " ", text)
    return " ".join(text.split())


def training_rows(path, tree):
    rows, excluded = [], Counter()
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        result = row["result"]
        analysis = result["analysis"]
        if analysis["status"] != "classified":
            excluded[analysis["status"]] += 1
            continue
        if (analysis["taxonomy_id"], analysis["taxonomy_version"]) != (
            tree.taxonomy_id,
            tree.version,
        ):
            raise ValueError("Annotation taxonomy mismatch")
        if "text" not in analysis["used_modalities"]:
            excluded["image_only_label"] += 1
            continue
        request = PreparationRequest.model_validate(row["request"])
        blocks = prepare(request).text_blocks
        # Descriptions often contain a longer copy of the title. Keep the complete copy.
        texts = list(dict.fromkeys(normalize_text(b.text) for b in blocks if b.text.strip()))
        texts = [t for t in texts if not any(t != u and t in u for u in texts)]
        text = "\n".join(texts)
        if not text.strip():
            excluded["no_text"] += 1
            continue
        labels = sorted({p[0] for p in analysis["topic_paths"]})
        if any(tree.nodes[n]["parent_id"] != tree.root for n in labels):
            raise ValueError("Expected broad topic IDs")
        rows.append(
            {
                "content_key": analysis["content_key"],
                "creator_id": request.content.creator_id,
                "source_revision": row["source_revision"],
                "text": text,
                "labels": labels,
                "published_at": request.content.published_at.isoformat()
                if request.content.published_at
                else None,
                "label_origin": row["label_origin"],
                "teacher_model_version": analysis["model_version"],
                "teacher_used_image": "image" in analysis["used_modalities"],
                "text_digest": digest(text.casefold()),
            }
        )
    return rows, dict(excluded)


def duplicate_groups(rows):
    """Connected duplicate groups using the existing text similarity policy."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    words = [set(re.findall(r"\w+", r["text"].casefold())) for r in rows]
    for i, row in enumerate(rows):
        for j in range(i):
            same = row["text_digest"] == rows[j]["text_digest"]
            if not same and min(len(words[i]), len(words[j])) >= 6:
                same = len(words[i] & words[j]) / len(words[i] | words[j]) >= 0.85
            if same:
                parent[find(i)] = find(j)
    groups = {}
    for i, row in enumerate(rows):
        groups.setdefault(find(i), []).append(row)
    return sorted(
        groups.values(),
        key=lambda g: (max(r["published_at"] or "" for r in g), min(r["content_key"] for r in g)),
    )


def split_rows(rows, previous=None):
    """Group identical and highly similar text; hold out the newest groups by source time."""
    ordered = duplicate_groups(rows)
    previous = previous or {}
    output, excluded = [], Counter()
    for index, group in enumerate(ordered):
        old_splits = {previous[r["content_key"]] for r in group if r["content_key"] in previous}
        if len(old_splits) > 1:
            raise ValueError(
                "New duplicates bridge previously locked splits; create a reviewed dataset version"
            )
        if old_splits:
            split = old_splits.pop()
        elif previous:
            split = "train"
        else:
            split = (
                "train"
                if index < len(ordered) * 0.8
                else "dev"
                if index < len(ordered) * 0.9
                else "test"
            )
        # Conflicting labels for the same text cannot teach a reliable text classifier.
        if len({tuple(r["labels"]) for r in group}) > 1:
            excluded["duplicate_label_conflict"] += len(group)
            continue
        # One example per duplicate group, newest source revision by content key tie-break.
        existing = [r for r in group if r["content_key"] in previous]
        chosen = max(existing or group, key=lambda r: (r["published_at"] or "", r["content_key"]))
        output.append(
            {**chosen, "split": split, "group_members": sorted(r["content_key"] for r in group)}
        )
        excluded["duplicate_copies"] += len(group) - 1
    return output, dict(excluded)


def continue_rows(rows, frozen):
    """Keep every frozen representative intact; quarantine new duplicate bridges."""
    canonical = {}
    for row in rows:
        key = row["content_key"]
        if key in canonical and canonical[key] != row:
            raise ValueError("Conflicting annotations for one content key")
        canonical[key] = row
    replay = {r["content_key"]: r for r in frozen}
    members = {key for r in frozen for key in r.get("group_members", [r["content_key"]])}
    for key, row in replay.items():
        if key not in canonical or any(
            canonical[key].get(k) != v
            for k, v in row.items()
            if k not in {"split", "group_members"}
        ):
            raise ValueError("Frozen example source or annotation changed; review required")
    output = list(frozen)
    excluded, audit = Counter(), []
    for group in duplicate_groups(list(canonical.values())):
        anchors = [r for r in group if r["content_key"] in replay]
        fresh = [r for r in group if r["content_key"] not in members]
        if anchors:
            conflict = len({tuple(r["labels"]) for r in group}) > 1
            reason = (
                "new_duplicate_bridge"
                if len(anchors) > 1
                else "new_label_conflict_with_frozen"
                if conflict
                else "new_duplicate_of_frozen"
            )
            excluded[reason] += len(fresh)
            if fresh:
                audit.append(
                    {
                        "reason": reason,
                        "excluded_keys": sorted(r["content_key"] for r in fresh),
                        "frozen_keys": sorted(r["content_key"] for r in anchors),
                    }
                )
            continue
        if not fresh:
            continue
        if len({tuple(r["labels"]) for r in group}) > 1:
            excluded["duplicate_label_conflict"] += len(fresh)
            audit.append(
                {
                    "reason": "duplicate_label_conflict",
                    "excluded_keys": sorted(r["content_key"] for r in fresh),
                    "frozen_keys": [],
                }
            )
            continue
        chosen = max(fresh, key=lambda r: (r["published_at"] or "", r["content_key"]))
        output.append(
            {**chosen, "split": "train", "group_members": sorted(r["content_key"] for r in fresh)}
        )
        excluded["duplicate_copies"] += len(fresh) - 1
    return output, dict(excluded), audit


def build(labels, output, previous=None):
    tree = load_taxonomy("draft-0.2")
    rows, excluded = training_rows(labels, tree)
    old = (
        []
        if previous is None
        else [
            json.loads(x)
            for x in (previous / "dataset.jsonl").read_text(encoding="utf8").splitlines()
        ]
    )
    all_keys = {r["content_key"] for r in rows}
    if old and not {r["content_key"] for r in old}.issubset(all_keys):
        raise ValueError(
            "Continued training requires previous examples for replay and locked evaluation"
        )
    audit = []
    if old:
        rows, dedup, audit = continue_rows(rows, old)
    else:
        rows, dedup = split_rows(rows)
    label_ids = sorted(n for n in tree.nodes if tree.nodes[n]["parent_id"] == tree.root)
    manifest = {
        "version": "phobert-broad-text-dataset-v1",
        "source_sha256": hashlib.sha256(labels.read_bytes()).hexdigest(),
        "taxonomy_checksum": digest(tree.document),
        "taxonomy_id": tree.taxonomy_id,
        "taxonomy_version": tree.version,
        "labels": label_ids,
        "excluded": {**excluded, **dedup},
        "split_policy": "chronological_duplicate_groups_80_10_10; existing assignments locked; new groups train",
        "label_quality": "AI weak supervision; no independent human test labels",
        "splits": {
            s: {
                "count": sum(r["split"] == s for r in rows),
                "labels": dict(Counter(n for r in rows if r["split"] == s for n in r["labels"])),
            }
            for s in ("train", "dev", "test")
        },
    }
    manifest["dataset_digest"] = digest(rows)
    if old:
        manifest["continuation_policy"] = "frozen-replay-new-duplicates-quarantined-v2"
        manifest["previous_dataset_digest"] = json.loads(
            (previous / "manifest.json").read_text(encoding="utf8")
        )["dataset_digest"]
    if output.exists():
        raise ValueError("Dataset output already exists; keep immutable versions")
    output.mkdir(parents=True)
    if old:
        (output / "continuation-exclusions.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in audit), encoding="utf8"
        )
    (output / "dataset.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8"
    )
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.labels, args.output, args.previous), ensure_ascii=True))


if __name__ == "__main__":
    main()
