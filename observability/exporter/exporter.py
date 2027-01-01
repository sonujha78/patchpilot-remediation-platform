import os, time
from pathlib import Path
import psycopg
from prometheus_client import start_http_server
from prometheus_client.core import GaugeMetricFamily, REGISTRY

class Collector:
    def collect(self):
        findings = GaugeMetricFamily("patchpilot_findings", "Open findings", labels=["service", "priority"])
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as db:
            rows = db.execute("""SELECT s, p, count(f.cve)
                FROM unnest(ARRAY['catalog','orders','notifications']) s
                CROSS JOIN unnest(ARRAY['P1','P2','P3']) p
                LEFT JOIN findings f ON f.service = s AND f.priority = p
                GROUP BY s, p""").fetchall()
        for service, priority, count in rows:
            findings.add_metric([service, priority], count)
        yield findings
        times = [f.stat().st_mtime for f in Path("/reports").glob("*.vulns.json")]
        age = time.time() - min(times) if times else 1e9
        yield GaugeMetricFamily("patchpilot_scan_age_seconds", "Age of oldest scan", value=age)

REGISTRY.register(Collector())
start_http_server(9100)
while True:
    time.sleep(3600)
