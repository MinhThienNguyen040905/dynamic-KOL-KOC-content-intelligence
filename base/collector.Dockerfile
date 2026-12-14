FROM node:24.13.0-bookworm-slim AS node-runtime
FROM app
COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node
COPY config/collector-requirements.txt /tmp/collector-requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r /tmp/collector-requirements.txt
RUN python -m playwright install --with-deps chromium
ENV PYTHONPATH=/opt/crawler
CMD ["python", "-m", "kol.collector_agent"]
