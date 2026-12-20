from kol.hierarchy_data import project
from kol.taxonomy import Taxonomy


def tree():
    specs = [
        ("root", None, 0),
        ("a", "root", 1),
        ("b", "root", 1),
        ("a.x", "a", 2),
        ("a.y", "a", 2),
        ("a.x.one", "a.x", 3),
    ]
    return Taxonomy(
        {
            "taxonomy_id": "test",
            "version": "test",
            "root_id": "root",
            "nodes": [{"id": n, "parent_id": p, "depth": d, "name": n} for n, p, d in specs],
        }
    )


def proposal(paths, image=False, evidence=None):
    return {
        "result": {
            "analysis": {
                "topic_paths": paths,
                "used_modalities": ["text", "image"] if image else ["text"],
            },
            "processing_details": {"evidence": evidence or []},
        }
    }


def test_parent_only_label_does_not_become_negative_examples_for_all_children():
    row = {"labels": ["a"], "text": "clear source"}
    result = project(row, proposal([["a"]]), tree())
    assert result["positive_nodes"] == ["a"]
    assert set(result["unknown_nodes"]) == {"a.x", "a.y", "a.x.one"}


def test_text_child_keeps_ancestors_but_deeper_nodes_remain_unknown():
    row = {"labels": ["a"], "text": "clear source"}
    result = project(row, proposal([["a", "a.x"]]), tree())
    assert result["positive_nodes"] == ["a", "a.x"]
    assert result["unknown_nodes"] == ["a.x.one"]


def test_image_only_detail_does_not_teach_text_model_visual_labels():
    row = {"labels": ["a"], "text": "clear source"}
    result = project(row, proposal([["a", "a.x", "a.x.one"]], image=True), tree())
    assert result["positive_nodes"] == ["a"] and not result["detail_has_text_evidence"]
    text_evidence = [
        {"node": "a.x", "modality": "text", "check": "exact_source_span", "quote": "clear"}
    ]
    result = project(
        row, proposal([["a", "a.x", "a.x.one"]], image=True, evidence=text_evidence), tree()
    )
    assert result["positive_nodes"] == ["a", "a.x"]
    assert "a.x.one" in result["unknown_nodes"]


def test_different_image_path_cannot_erase_known_text_positive():
    evidence = [
        {"node": "a.x.one", "modality": "text", "check": "exact_source_span", "quote": "clear"}
    ]
    result = project(
        {"labels": ["a"], "text": "clear source"},
        proposal([["a", "a.x", "a.x.one"], ["a", "a.y"]], image=True, evidence=evidence),
        tree(),
    )
    assert "a.x.one" in result["positive_nodes"] and "a.x.one" not in result["unknown_nodes"]
    assert "a.y" in result["unknown_nodes"]
