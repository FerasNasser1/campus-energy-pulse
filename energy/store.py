"""Atomic stores for a single simulated stream consumer."""
import json
import os
import sqlite3


class SQLiteStore:
    """Portable contract-test backend with the same transaction layout as Delta."""

    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        with self.connection:
            self.connection.execute(
                "CREATE TABLE IF NOT EXISTS ledger (kind TEXT, id TEXT, payload TEXT, PRIMARY KEY(kind,id))"
            )

    def snapshot(self):
        return {(kind, key): json.loads(value) for kind, key, value in self.connection.execute(
            "SELECT kind,id,payload FROM ledger"
        )}

    def commit(self, rows):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO ledger VALUES (?,?,?) ON CONFLICT(kind,id) DO UPDATE SET payload=excluded.payload",
                [(kind, key, json.dumps(row)) for (kind, key), row in rows.items()],
            )

    def close(self):
        self.connection.close()


class DeltaStore:
    """PySpark/Delta backend. Each batch and checkpoint share one MERGE commit."""

    def __init__(self, path):
        from delta import DeltaTable, configure_spark_with_delta_pip
        from pyspark.sql import SparkSession
        from pyspark.sql.types import StringType, StructField, StructType

        os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
        builder = (SparkSession.builder.master("local[2]").appName("CampusEnergyPulse")
                   .config("spark.ui.enabled", "false")
                   .config("spark.sql.session.timeZone", "UTC")
                   .config("spark.sql.shuffle.partitions", "2")
                   .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
                   .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
        self.spark = configure_spark_with_delta_pip(builder).getOrCreate()
        self.spark.sparkContext.setLogLevel("ERROR")
        self.path = str(path.resolve())
        self.schema = StructType([StructField(name, StringType(), False) for name in ("kind", "id", "payload")])
        if not DeltaTable.isDeltaTable(self.spark, self.path):
            self.spark.createDataFrame([], self.schema).write.format("delta").mode("errorifexists").save(self.path)
        self.table = DeltaTable.forPath(self.spark, self.path)

    def snapshot(self):
        return {(r.kind, r.id): json.loads(r.payload) for r in self.table.toDF().collect()}

    def commit(self, rows):
        source = self.spark.createDataFrame(
            [(kind, key, json.dumps(row)) for (kind, key), row in rows.items()], self.schema
        )
        (self.table.alias("target")
         .merge(source.alias("source"), "target.kind = source.kind AND target.id = source.id")
         .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())

    def close(self):
        self.spark.stop()
