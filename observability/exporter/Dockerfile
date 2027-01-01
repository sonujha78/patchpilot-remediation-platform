FROM python:3.12-slim-bookworm
RUN pip install --no-cache-dir "psycopg[binary]" prometheus_client
COPY exporter.py /app/exporter.py
USER nobody
CMD ["python", "/app/exporter.py"]
