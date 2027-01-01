import json, os
import psycopg, requests
from risk import score, priority

KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
EPSS_URL = "https://api.first.org/data/v1/epss"

def cve_of(match):
    ids = [match["vulnerability"]["id"]] + [r["id"] for r in match.get("relatedVulnerabilities", [])]
    return next((i for i in ids if i.startswith("CVE-")), ids[0])

def get_json(url, **params):
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    return r.json()

reports = {}
for s in ("catalog", "orders", "notifications"):
    with open(f"reports/{s}.vulns.json") as f:
        reports[s] = json.load(f)["matches"]

kev = {v["cveID"] for v in get_json(KEV_URL)["vulnerabilities"]}
cves = sorted({cve_of(m) for ms in reports.values() for m in ms if cve_of(m).startswith("CVE-")})
epss = {}
for i in range(0, len(cves), 100):
    for row in get_json(EPSS_URL, cve=",".join(cves[i:i + 100]))["data"]:
        epss[row["cve"]] = float(row["epss"])

with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    db.execute("""CREATE TABLE IF NOT EXISTS findings (
        service text, cve text, package text, version text, fixed_in text,
        severity text, epss real, in_kev boolean, score real, priority text,
        PRIMARY KEY (service, cve, package, version))""")
    for service, matches in reports.items():
        db.execute("DELETE FROM findings WHERE service = %s", (service,))
        for m in matches:
            v, a, cve = m["vulnerability"], m["artifact"], cve_of(m)
            e, k = epss.get(cve, 0.0), cve in kev
            points = score(v["severity"], e, k)
            db.execute(
                "INSERT INTO findings VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (service, cve, a["name"], a["version"], ", ".join(v.get("fix", {}).get("versions", [])),
                 v["severity"], e, k, points, priority(points, k)))
    for row in db.execute("SELECT priority, count(*), count(*) FILTER (WHERE fixed_in <> '') FROM findings GROUP BY 1 ORDER BY 1"):
        print(f"{row[0]}: {row[1]} findings, {row[2]} fixable")
