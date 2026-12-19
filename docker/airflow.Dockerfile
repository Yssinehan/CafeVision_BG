# Airflow est isole dans son propre venv : ses contraintes ne touchent pas celles de Spark / GE / MLflow
FROM cafevision-bigdata/pipeline:1.0.0
USER root
RUN python -m venv /opt/airflow \
 && /opt/airflow/bin/pip install "apache-airflow[postgres]==2.11.0" \
      --constraint https://raw.githubusercontent.com/apache/airflow/constraints-2.11.0/constraints-3.11.txt \
 && ln -s /opt/airflow/bin/airflow /usr/local/bin/airflow
COPY docker/airflow-entrypoint.sh /usr/local/bin/airflow-entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/airflow-entrypoint.sh && chmod 755 /usr/local/bin/airflow-entrypoint.sh
USER cafe
ENV AIRFLOW_HOME=/airflow
CMD ["airflow-entrypoint.sh"]
