# /// script
# dependencies = ["google-auth", "requests"]
# ///
"""Google Search Console for covfefe.au, through a service account.

    uv run site/gsc.py sites                 # properties the account can see, and its permission
    uv run site/gsc.py submit                # (re)submit sitemap.xml, show sitemap status
    uv run site/gsc.py inspect [N]           # index status of every sitemap URL (API cap: 2,000/day)
    uv run site/gsc.py queries [DAYS]        # top queries and pages by impressions

Key: ~/gsc-service-account.json (override with GSC_KEY). The account is a user on the
sc-domain:covfefe.au property in Search Console; it needs no Cloud IAM roles.
"""
import os
import sys
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from urllib.parse import quote

import requests
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SITE = "sc-domain:covfefe.au"
SITEMAP = "https://covfefe.au/sitemap.xml"
API = "https://searchconsole.googleapis.com"
KEY = os.environ.get("GSC_KEY", os.path.expanduser("~/gsc-service-account.json"))


def session():
    creds = service_account.Credentials.from_service_account_file(
        KEY, scopes=["https://www.googleapis.com/auth/webmasters"])
    return AuthorizedSession(creds)


def call(s, method, path, **kw):
    r = s.request(method, API + path, **kw)
    if not r.ok:
        sys.exit(f"{method} {path} -> {r.status_code}: {r.text[:400]}")
    return r.json() if r.content else {}


def sites(s):
    for e in call(s, "GET", "/webmasters/v3/sites").get("siteEntry", []):
        print(f"{e['siteUrl']:30s} {e['permissionLevel']}")


def submit(s):
    base = f"/webmasters/v3/sites/{quote(SITE, safe='')}/sitemaps"
    call(s, "PUT", f"{base}/{quote(SITEMAP, safe='')}")
    for m in call(s, "GET", base).get("sitemap", []):
        n = sum(int(c.get("submitted", 0)) for c in m.get("contents", []))
        print(f"{m['path']}  submitted {m.get('lastSubmitted', '-')}  read {m.get('lastDownloaded', 'not yet')}  "
              f"urls {n}  errors {m.get('errors', 0)}  warnings {m.get('warnings', 0)}  pending {m.get('isPending')}")


def inspect(s, limit=None):
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [u.text for u in ET.fromstring(requests.get(SITEMAP, timeout=30).content).findall("s:url/s:loc", ns)]
    tally = {}
    for u in urls[:limit]:
        r = call(s, "POST", "/v1/urlInspection/index:inspect", json={"inspectionUrl": u, "siteUrl": SITE})
        st = r["inspectionResult"]["indexStatusResult"]
        cov = st.get("coverageState", "?")
        tally[cov] = tally.get(cov, 0) + 1
        canon = st.get("googleCanonical")
        note = f"  google canonical: {canon}" if canon and canon.rstrip("/") != u.rstrip("/") else ""
        print(f"{cov:42s} {st.get('lastCrawlTime', 'never')[:10]:10s} {u}{note}")
    print()
    for k, v in sorted(tally.items(), key=lambda x: -x[1]):
        print(f"{v:4d}  {k}")


def queries(s, days=90):
    end = date.today() - timedelta(days=2)   # the last two days are not final yet
    body = {"startDate": str(end - timedelta(days=days)), "endDate": str(end), "rowLimit": 25}
    path = f"/webmasters/v3/sites/{quote(SITE, safe='')}/searchAnalytics/query"
    for dim in ("query", "page"):
        rows = call(s, "POST", path, json={**body, "dimensions": [dim]}).get("rows", [])
        print(f"\n== top {dim}s, {body['startDate']} .. {body['endDate']} ({len(rows)} rows)")
        print(f"{'clicks':>7} {'impr':>7} {'ctr':>6} {'pos':>5}  {dim}")
        for r in sorted(rows, key=lambda r: -r["impressions"]):
            print(f"{r['clicks']:7.0f} {r['impressions']:7.0f} {r['ctr']:6.1%} {r['position']:5.1f}  {r['keys'][0]}")


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["sites"]
    s = session()
    {"sites": lambda: sites(s), "submit": lambda: submit(s),
     "inspect": lambda: inspect(s, int(rest[0]) if rest else None),
     "queries": lambda: queries(s, int(rest[0]) if rest else 90)}[cmd]()
