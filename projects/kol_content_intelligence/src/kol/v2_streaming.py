"""V2 Spark raw normalization and canonical result sink with separate checkpoints."""

import json

from kol import v2_store
from kol.broker import Publisher
from kol.config import settings
from kol.v2_events import ContentEnvelope


def raw_partition(rows):
    publisher = Publisher()
    for row in rows:
        try:
            event = ContentEnvelope.model_validate_json(row.raw)
            v2_store.submit(event, "kafka")
        except (ValueError, TypeError, KeyError) as exc:
            publisher.send(
                "pipeline.v2.dlq",
                f"{row.partition}:{row.offset}",
                {"stage": "raw", "error_type": type(exc).__name__, "input": row.raw},
            )
    publisher.flush()
    v2_store.flush_outbox(publisher)


def result_partition(rows):
    publisher = Publisher()
    for row in rows:
        try:
            event = json.loads(row.raw)
            v2_store.complete(event["job_id"], event["body"])
        except (ValueError, TypeError, KeyError) as exc:
            publisher.send(
                "pipeline.v2.dlq",
                f"{row.partition}:{row.offset}",
                {"stage": "results", "error_type": type(exc).__name__, "input": row.raw},
            )
    publisher.flush()


def main():
    from pyspark.sql import SparkSession

    spark = SparkSession.builder.appName("kol-content-v2").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    def source(topic):
        return (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", settings.kafka_servers)
            .option("subscribe", topic)
            .option("startingOffsets", "earliest")
            .option("maxOffsetsPerTrigger", 50)
            .load()
            .selectExpr("CAST(value AS STRING) AS raw", "partition", "offset")
        )

    def raw_batch(batch, batch_id):
        batch.persist()
        try:
            batch.write.mode("overwrite").parquet(f"/data/archive/v2/raw/batch-{batch_id}")
            batch.foreachPartition(raw_partition)
        finally:
            batch.unpersist()

    (
        source("content.v2.raw")
        .writeStream.foreachBatch(raw_batch)
        .option("checkpointLocation", "/data/checkpoints/normalize-v2")
        .trigger(processingTime="5 seconds")
        .start()
    )
    (
        source("ai.v2.results")
        .writeStream.foreachBatch(lambda batch, _: batch.foreachPartition(result_partition))
        .option("checkpointLocation", "/data/checkpoints/results-v2")
        .trigger(processingTime="5 seconds")
        .start()
    )
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
