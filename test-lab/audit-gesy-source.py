#!/usr/bin/env python3
"""Read-only discovery of public HIO inpatient directory sources.

A retrieved document/link is NOT proof of a current contract. No provider
records are imported and no production pack is touched.
"""
import datetime
import hashlib
import json
import pathlib
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser

SOURCES = [
    "https://www.gesy.org.cy/provider-search",
    "https://www.gesy.org.cy/sites/Sites?d=Desktop&locale=el_GR&lookuphost=%2Fel-gr%2F&lookuppage=hioprovidersofinpatienthealthcareeligibility",
    "https://www.gov.cy/moh/parochoi-ygeionomikon-ypiresion/",
]
OUT = pathlib.Path("gesy-source-audit.json")

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchor = None
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            self.anchor = [href, []] if href else None
    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor[1].append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            self.links.append((self.anchor[0], " ".join(self.anchor[1])))
            self.anchor = None

def approved(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and (
        p.hostname in {"gesy.org.cy", "www.gesy.org.cy", "gov.cy", "www.gov.cy"}
    ) and not p.username and not p.password

def discover(base, html):
    parser = Links()
    parser.feed(html)
    result = {}
    for href, label in parser.links:
        url = urllib.parse.urljoin(base, href)
        if not approved(url):
            continue
        label = " ".join(label.split())
        decoded = urllib.parse.unquote(url).casefold()
        evidence = (label.casefold() + " " + decoded)
        hospital = any(t in evidence for t in (
            "νοσηλευτηρ", "νοσηλευτήρ", "νοσηλευτηρί", "hospital", "inpatient"
        ))
        directory = any(t in evidence for t in (
            "κατάλογ", "καταλογ", "list", "contract", "companies", "provider"
        ))
        if hospital and directory:
            result[url] = {"url": url, "label": label,
                "document_link": bool(re.search(r"\.(pdf|xlsx|csv)(?:$|[?#&])", decoded)),
                "status": "requires_source_and_effective_date_review"}
    return list(result.values())

def main():
    report = {"checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "sources": [], "production_modified": False, "contracts_verified": 0}
    for url in SOURCES:
        record = {"url": url}
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "TapLoc public directory QA/1.0"})
            with urllib.request.urlopen(request, timeout=20) as response:
                final = response.geturl()
                if not approved(final):
                    raise ValueError("unexpected redirect host")
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise ValueError("response exceeds audit size limit")
                kind = response.headers.get_content_type()
                if kind not in ("text/html", "application/xhtml+xml"):
                    raise ValueError("not a public HTML directory")
                record.update(status=response.status, final_url=final,
                    content_sha256=hashlib.sha256(raw).hexdigest(),
                    links=discover(final, raw.decode(response.headers.get_content_charset() or "utf-8", errors="replace")))
        except Exception as exc:
            record["error"] = str(exc)
        report["sources"].append(record)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps(report, ensure_ascii=False))
    # A probe with zero links is incomplete, not a successful data import.
    print("GESY_SOURCE_PROBE", json.dumps({
        "reachable": sum("status" in r for r in report["sources"]),
        "candidate_links": sum(len(r.get("links", [])) for r in report["sources"]),
        "contracts_verified": 0}))

if __name__ == "__main__":
    main()
