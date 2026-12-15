"""Publish durable V2 events independently of crawl, import and inference latency."""

import json
import time

from kol.broker import Publisher
from kol.v2_store import flush_outbox


def main():
    publisher = None
    while True:
        try:
            publisher = publisher or Publisher()
            sent = flush_outbox(publisher)
        except Exception as exc:
            print(json.dumps({"outbox_error_type": type(exc).__name__}), flush=True)
            # Publisher retains delivery errors; replace it after a failed delivery.
            publisher = None
            sent = 0
        time.sleep(0.1 if sent else 1)


if __name__ == "__main__":
    main()
