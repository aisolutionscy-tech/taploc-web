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
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

SOURCES = [
    "https://www.gesy.org.cy/provider-search",
    "https://www.gesy.org.cy/sites/Sites?d=Desktop&locale=el_GR&lookuphost=%2Fel-gr%2F&lookuppage=hioprovidersofinpatienthealthcareeligibility",
    "https://www.gov.cy/moh/parochoi-ygeionomikon-ypiresion/",
]
# Exact document currently linked from the official HIO inpatient eligibility page.
# It is fingerprinted as evidence only; its dated filename is deliberately exposed
# so a reviewer cannot mistake it for proof of a current provider contract.
OFFICIAL_DOCUMENTS = [{
    "url": "https://www.gesy.org.cy/el-gr/announcementdef/ghs-contracted-inpatient-companies--v-12.6.24.pdf",
    "landing_page": SOURCES[1],
    "label": "Κατάλογος Νοσηλευτηρίων ΓεΣΥ",
}]
LIVE_DIRECTORY_CHECKPOINT = {
    "source": "https://www.gesy.org.cy/provider-search",
    "checked_at": "2026-12-17",
    "filter": "ΠΑΡΟΧΕΙΣ ΥΠΗΡΕΣΙΩΝ ΦΡΟΝΤΙΔΑΣ ΥΓΕΙΑΣ / Ενδονοσοκομειακή Περίθαλψη",
    "result_count": 75,
    "sampled_rows": [
        {"code": "C1050", "name": "MEDITERRANEAN HOSPITAL OF CYPRUS (MHOC) LIMITED"},
        {"code": "C2222", "name": "LITO PRIVATE HOSPITAL"},
        {"code": "C2225", "name": "ΑΠΟΛΛΩΝΕΙΟ ΙΔΙΩΤΙΚΟ ΝΟΣΟΚΟΜΕΙΟ ΛΤΔ"},
        {"code": "C2226", "name": "ΑΡΕΤΑΙΕΙΟΝ ΙΔΙΩΤΙΚΟ ΝΟΣΟΚΟΜΕΙΟ"},
        {"code": "C1070", "name": "ΙΔΙΩΤΙΚΟ ΝΟΣΟΚΟΜΕΙΟ ΕΥΑΓΓΕΛΙΣΜΟΣ"},
        {"code": "C3061", "name": "ΠΟΛΥΚΛΙΝΙΚΗ ΥΓΕΙΑ ΙΔΙΩΤΙΚΟ ΝΟΣΟΚΟΜΕΙΟ ΛΙΜΙΤΕΔ"},
        {"code": "C2231", "name": "ΤΙΜΙΟΣ ΣΤΑΥΡΟΣ ΙΔΙΩΤΙΚΟ ΝΟΣΟΚΟΜΕΙΟ"},
        {"code": "C2356", "name": "SAINT GEORGE & BLUE CROSS PRIVATE HOSPITAL LTD (ΑΓΙΟΣ ΓΕΩΡΓΙΟΣ)"},
        {"code": "C1513", "name": "SAINT GEORGE & BLUE CROSS PRIVATE HOSPITAL LTD (ΚΥΑΝΟΣ ΣΤΑΥΡΟΣ)"},
        {"code": "C2224", "name": "SAINT RAPHAEL PRIVATE HOSPITAL LIMITED"},
        {"code": "C2819", "name": "THE HIPPOCRATEON PRIVATE HOSPITAL LIMITED"},
        {"code": "C1282", "name": "P.P. IASIS HOSPITAL"},
        {"code": "C2094", "name": "ROYAL ARTEMIS CLINIC PUBLIC COMPANY LIMITED"},
        {"code": "C2219", "name": "NAPA OLYMPIC PRIVATE HOSPITAL"},
        {"code": "C1006", "name": "SANTA MARINA POLYCLINIC LIMITED"}
    ],
    "sample_only": True,
    "provider_identity_verified_in_live_registry": True,
    "coordinates_verified": False,
    "production_imported": False
}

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

def read_public(url, limit, timeouts=(12, 25)):
    """Bounded retry for transient network failures; HTTP denials are not retried."""
    last = None
    for attempt, timeout in enumerate(timeouts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "TapLoc public directory QA/1.0"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                final = response.geturl()
                if not approved(final):
                    raise ValueError("unexpected redirect host")
                raw = response.read(limit + 1)
                if len(raw) > limit:
                    raise ValueError("response exceeds audit size limit")
                return {
                    "status": response.status,
                    "final_url": final,
                    "content_type": response.headers.get_content_type(),
                    "charset": response.headers.get_content_charset(),
                    "last_modified": response.headers.get("Last-Modified"),
                    "raw": raw,
                    "attempts": attempt + 1,
                }
        except urllib.error.HTTPError:
            raise
        except (TimeoutError, urllib.error.URLError) as exc:
            last = exc
            if attempt + 1 == len(timeouts):
                raise
    raise last or RuntimeError("public fetch failed")

def inspect_document(url):
    """Fingerprint an official PDF without treating it as current-contract proof."""
    try:
        fetched = read_public(url, 5_000_000)
        raw = fetched.pop("raw")
        kind = fetched["content_type"]
        if kind != "application/pdf" and not raw.startswith(b"%PDF-"):
            raise ValueError("linked document is not a PDF")
        date = re.search(r"(?<!\d)(\d{1,2})[.-](\d{1,2})[.-](\d{2,4})(?!\d)", urllib.parse.unquote(url))
        fetched.update(
            content_sha256=hashlib.sha256(raw).hexdigest(),
            size_bytes=len(raw),
            filename_date="-".join(date.groups()) if date else None,
            contracts_verified=0,
            status_label="requires_provider_and_effective_date_review",
        )
        return fetched
    except Exception as exc:
        return {"error": str(exc), "contracts_verified": 0}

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
        "sources": [], "official_documents": [], "live_directory_checkpoint": LIVE_DIRECTORY_CHECKPOINT, "production_modified": False, "contracts_verified": 0}
    for document in OFFICIAL_DOCUMENTS:
        record = dict(document)
        record["document_audit"] = inspect_document(document["url"])
        report["official_documents"].append(record)
    for url in SOURCES:
        record = {"url": url}
        try:
            fetched = read_public(url, 2_000_000)
            raw = fetched.pop("raw")
            kind = fetched["content_type"]
            if kind not in ("text/html", "application/xhtml+xml"):
                raise ValueError("not a public HTML directory")
            links = discover(fetched["final_url"],
                raw.decode(fetched["charset"] or "utf-8", errors="replace"))
            for link in links:
                if link["document_link"] and urllib.parse.urlsplit(link["url"]).path.casefold().endswith(".pdf"):
                    link["document_audit"] = inspect_document(link["url"])
            record.update(fetched, content_sha256=hashlib.sha256(raw).hexdigest(), links=links)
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
