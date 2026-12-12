"""Load and validate the versioned draft tree; loading does not approve it."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from importlib.resources import files


class Taxonomy:
    def __init__(self, document):
        self.document = document
        self.taxonomy_id = document["taxonomy_id"]
        self.version = document["version"]
        self.root = document["root_id"]
        nodes = document["nodes"]
        self.nodes = {node["id"]: node for node in nodes}
        if len(self.nodes) != len(nodes) or self.root not in self.nodes:
            raise ValueError("Duplicate nodes or missing taxonomy root")
        roots = [node["id"] for node in nodes if node["parent_id"] is None]
        if roots != [self.root]:
            raise ValueError("Taxonomy must have one technical root")
        for node in nodes:
            path, current = [], node["id"]
            while current is not None:
                if current in path or current not in self.nodes:
                    raise ValueError("Cycle or orphan in taxonomy")
                path.append(current)
                current = self.nodes[current]["parent_id"]
            if path[-1] != self.root or node["depth"] != len(path) - 1:
                raise ValueError("Disconnected taxonomy or invalid depth")

    def validate_paths(self, paths):
        seen = set()
        for path in paths:
            if not path or tuple(path) in seen:
                raise ValueError("Empty or duplicate topic path")
            seen.add(tuple(path))
            parent = self.root
            for node_id in path:
                node = self.nodes.get(node_id)
                if node_id == self.root or node is None or node["parent_id"] != parent:
                    raise ValueError("Topic path must follow the tree from level 1")
                parent = node_id
        for path in seen:
            if any(path != other and other[: len(path)] == path for other in seen):
                raise ValueError("Ancestor-only paths are redundant")
        return {node for path in paths for node in path}


@lru_cache(maxsize=1)
def packaged_taxonomy():
    resource = files("kol").joinpath("taxonomies/kol-topics-draft-v0.2.json")
    return Taxonomy(json.loads(resource.read_text(encoding="utf-8")))


_resolver = ContextVar("taxonomy_resolver", default=None)


@contextmanager
def taxonomy_scope(resolver):
    """Resolve versions within one request/client call, without global tree mutation."""
    token = _resolver.set(resolver)
    try:
        yield
    finally:
        _resolver.reset(token)


def load_taxonomy(version=None):
    resolver = _resolver.get()
    if resolver is not None:
        return resolver(version)
    taxonomy = packaged_taxonomy()
    if version is not None and version != taxonomy.version:
        raise ValueError("Unknown taxonomy version")
    return taxonomy
