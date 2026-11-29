"""Collector registry. Unsupported sources fail explicitly before network activity."""

from content_labeler.collectors.youtube import collect_youtube

COLLECTORS = {"youtube": collect_youtube}


def require_supported(sources):
    unsupported = sorted(
        {source.platform for source in sources if source.platform not in COLLECTORS}
    )
    if unsupported:
        raise ValueError("Collectors not implemented: " + ", ".join(unsupported))
