FROM apache/superset:latest

USER root
RUN uv pip install --python /app/.venv/bin/python duckdb-engine 'duckdb==1.5.6'
COPY init_superset_db.py /app/init_superset_db.py
USER superset
