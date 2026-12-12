"""Read-only runtime check executed by the Celery worker; never submits content/model calls."""

from datetime import datetime, timedelta, timezone

from airflow.sdk import DAG, task

with DAG(
    dag_id="kol_system_check",
    description="Verify API, AI readiness and Kafka from an Airflow Celery worker",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=5),
    default_args={"retries": 0},
    tags=["se363", "v2", "health"],
) as dag:

    @task
    def check_application():
        import json
        import os
        from urllib.request import urlopen

        url = os.getenv("PROJECT_API_URL", "http://api:8000")
        with urlopen(url + "/v2/pipeline/health", timeout=15) as response:
            if json.load(response)["status"] != "ok":
                raise RuntimeError("Application database is not ready")

    @task
    def check_ai():
        import json
        import os
        from urllib.request import urlopen

        url = os.getenv("V2_AI_SERVICE_URL", "http://ai-v2:8002")
        with urlopen(url + "/ready", timeout=15) as response:
            if json.load(response)["status"] != "ready":
                raise RuntimeError("Ollama models are not ready")

    @task
    def check_kafka():
        import os

        from confluent_kafka.admin import AdminClient

        client = AdminClient(
            {"bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:29092")}
        )
        topics = client.list_topics(timeout=15).topics
        expected = {"content.v2.raw", "ai.v2.requests", "ai.v2.results", "pipeline.v2.dlq"}
        if not expected.issubset(topics):
            raise RuntimeError("V2 Kafka topics are missing")

    check_application() >> check_ai() >> check_kafka()
