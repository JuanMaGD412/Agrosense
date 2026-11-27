"""Optional real Apache Spark RDD implementation."""
import time

from .common import FEATURES, usable_rows


def analyze(rows, master="local[*]"):
    data = usable_rows(rows)
    try:
        from pyspark.sql import SparkSession
    except ImportError:
        return {"name": "Resumen distribuido con Spark", "technique": "RDD map + reduceByKey",
                "available": False, "rows_processed": 0,
                "message": "PySpark no está instalado. Instala con: python -m pip install pyspark"}
    started = time.perf_counter()
    spark = SparkSession.builder.appName("AgroSenseAnalytics").master(master).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    keys = list(FEATURES)
    try:
        rdd = spark.sparkContext.parallelize(data, max(1, min(8, spark.sparkContext.defaultParallelism)))
        mapped = rdd.map(lambda row: (int(row["zone_id"]), (1, tuple(float(row[key]) for key in keys))))
        reduced = mapped.reduceByKey(lambda left, right: (left[0]+right[0], tuple(a+b for a,b in zip(left[1],right[1])))
                                     ).collect()
        zones = {str(zone): {"reading_count": count, **{f"mean_{key}": round(sums[i]/count,4) for i,key in enumerate(keys)}}
                 for zone,(count,sums) in sorted(reduced)}
        partitions = rdd.getNumPartitions()
        return {"name": "Resumen distribuido con Spark", "technique": "RDD map + reduceByKey",
                "available": True, "master": master, "partitions": partitions, "rows_processed": len(data),
                "zones": zones, "elapsed_seconds": round(time.perf_counter()-started,4),
                "transformations": ["parallelize", "map", "reduceByKey"], "action": "collect"}
    finally:
        spark.stop()
