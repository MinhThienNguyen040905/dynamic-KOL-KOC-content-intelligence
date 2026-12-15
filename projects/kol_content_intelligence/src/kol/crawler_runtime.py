"""Project-owned adapter around an immutable external crawler snapshot."""


def main():
    from contextlib import ExitStack, contextmanager

    from se363_crawler import bulk, cli, discovery, media

    from kol.tiktok_source import BrowserDetails, SourceError, item_job, jobs, media_uri

    original = discovery.video_jobs
    original_download = media.download_direct
    original_media = bulk.download_media
    lifetime = ExitStack()
    active = None

    @contextmanager
    def reader(options):
        nonlocal active
        if active is None:
            active = lifetime.enter_context(BrowserDetails(options))
        yield active

    def video_jobs(url, options):
        if discovery.platform(url) == "tiktok":
            # The browser session remains alive while the external coordinator downloads.
            if max(options.get("download_workers") or 1, options.get("upload_workers") or 1) > 1:
                from se363_crawler.collectors import CollectionError

                raise CollectionError("source_parallel_not_supported")
            yield from jobs(url, options, reader=reader)
        else:
            yield from original(url, options)

    discovery.video_jobs = video_jobs

    def download(item, directory, options):
        if active is not None and item.get("kind") == "video" and media_uri(item.get("source_uri")):
            return active.download(item, directory, options)
        return original_download(item, directory, options)

    media.download_direct = download

    def download_media(record, run, plans, options):
        # Resume processes saved jobs before discovery; reopen the same source normally
        # to refresh expiring CDN references without changing source metadata/revision.
        if record.get("source") == "tiktok" and (
            active is None or getattr(active, "last_url", None) != record["url"]
        ):
            from pathlib import Path

            from se363_crawler.storage import redact, write_json

            with reader(options) as session:
                native = record["source_id"]
                profile = record["url"].split("/video/", 1)[0]
                fresh = item_job(session.read(record["url"]), profile, native)
                if fresh["record"]["source_revision"] != record["source_revision"]:
                    raise SourceError("source_revision_changed")
                assets = {m["media_id"]: m for m in fresh["record"]["media"]}
                for asset in record["media"]:
                    if asset["status"] != "ready" and asset["media_id"] in assets:
                        asset["source_uri"] = assets[asset["media_id"]]["source_uri"]
                write_json(
                    Path(run) / "source-responses" / (native + "-refresh.json"),
                    redact(fresh["raw"]),
                )
        return original_media(record, run, plans, options)

    bulk.download_media = download_media
    try:
        return cli.main()
    finally:
        discovery.video_jobs = original
        media.download_direct = original_download
        bulk.download_media = original_media
        lifetime.close()


if __name__ == "__main__":
    raise SystemExit(main())
