# Image unique des traitements : Spark, Delta, Great Expectations, MLflow, Streamlit, producteurs Kafka
FROM python:3.11-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps curl tini \
 && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    GX_ANALYTICS_ENABLED=false GIT_PYTHON_REFRESH=quiet MPLCONFIGDIR=/tmp/mpl

COPY requirements.txt requirements-dev.txt /tmp/
RUN pip install -r /tmp/requirements.txt -r /tmp/requirements-dev.txt

# Les JAR sont figes dans l'image : aucun telechargement Maven a l'execution
RUN set -eux; cd "$(python -c 'import pyspark,os;print(os.path.dirname(pyspark.__file__))')/jars"; \
    M=https://repo1.maven.org/maven2; \
    for p in \
      io/delta/delta-spark_2.12/3.3.2/delta-spark_2.12-3.3.2.jar \
      io/delta/delta-storage/3.3.2/delta-storage-3.3.2.jar \
      org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.6/spark-sql-kafka-0-10_2.12-3.5.6.jar \
      org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.6/spark-token-provider-kafka-0-10_2.12-3.5.6.jar \
      org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar \
      org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar \
      org/postgresql/postgresql/42.7.7/postgresql-42.7.7.jar; \
    do curl -fsSLO --retry 5 "$M/$p"; done

RUN useradd --create-home --uid 10001 cafe \
 && mkdir -p /lake /mlflow /airflow /app \
 && chown -R cafe:cafe /lake /mlflow /airflow /app
USER cafe
WORKDIR /app
ENV PYTHONPATH=/app LAKE_ROOT=/lake
ENTRYPOINT ["tini", "--"]
CMD ["python", "-m", "processing.pipeline", "--help"]
