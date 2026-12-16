#!/usr/bin/env python3
"""Read-only secondary healthcare-directory review. FCDO source is not exhaustive.
Never treats a secondary GeSY label as a current HIO contract or publishes a pack.
"""
import datetime,gzip,hashlib,json,pathlib,re,sqlite3,tempfile,unicodedata,urllib.request
from html.parser import HTMLParser
from collections import Counter

URL="https://www.gov.uk/government/publications/cyprus-hospitals/list-of-hospitals-in-cyprus"
LICENSE="Open Government Licence v3.0"
class TableRows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.row=[]
        if tag in ("td","th") and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()));self.cell=None
        if tag=="tr" and self.row is not None:
            self.rows.append(self.row);self.row=None

def key(v):
    return "".join(c for c in unicodedata.normalize("NFKD",v or "").casefold() if c.isalnum())
def phone(v):
    s=re.sub(r"[^0-9]","",v or "")
    if len(s)==11 and s.startswith("357"):s=s[3:]
    elif len(s)==13 and s.startswith("00357"):s=s[5:]
    return s if len(s)==8 else ""

def extract(html):
    parser=TableRows();parser.feed(html)
    header=["Name of medical facility","Email","Telephone","Address","English speaking staff","Main specialisation","Public/Private facility","Accreditation"]
    if header not in parser.rows:raise ValueError("Expected source table header missing")
    result=[]
    for row in parser.rows[parser.rows.index(header)+1:]:
        if len(row)!=8 or row[6].casefold() not in ("private","public"):continue
        name,_,number,address,_,_,sector,accreditation=row
        if sector.casefold()=="private" and re.search(r"\bGESY\b",accreditation,re.I):
            result.append(dict(name=name,phone=number,address=address,
                source=URL,source_label="FCDO lists GeSY",hio_contract_verified=False))
    if not result:raise ValueError("No matching rows; source layout or content changed")
    if len({key(r["name"]) for r in result})!=len(result):raise ValueError("Duplicate directory identities")
    return result

def review(rows,mapped):
    for r in rows:
        number=phone(r["phone"]);name=key(r["name"])
        matches=[]
        for p in mapped:
            if p["location_quality"] in ("approximate","unlocated"):continue
            if not (isinstance(p["lat"],(float,int)) and isinstance(p["lon"],(float,int)) and 34<=p["lat"]<=36 and 31<=p["lon"]<=35):continue
            same_name=bool(name and key(p["name"])==name)
            same_phone=bool(number and phone(p["phone"])==number)
            if same_name or same_phone:
                matches.append(dict(map_id=p["id"],name=p["name"],lat=p["lat"],lon=p["lon"],
                    name_agrees=same_name,phone_agrees=same_phone))
        r["map_candidates"]=matches
        r["status"]="requires_hio_contract_and_location_review"
    return rows

def main():
    report=dict(checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        source=URL,license=LICENSE,production_modified=False,contracts_verified=0)
    try:
        req=urllib.request.Request(URL,headers={"User-Agent":"TapLoc public directory QA/1.0"})
        with urllib.request.urlopen(req,timeout=25) as res:
            if not res.geturl().startswith("https://www.gov.uk/"):raise ValueError("Unexpected redirect")
            raw=res.read(2_000_001)
        if len(raw)>2_000_000:raise ValueError("Source too large")
        html=raw.decode("utf-8")
        rows=extract(html)
        report["source_sha256"]=hashlib.sha256(raw).hexdigest()
        # Verify the source date from page metadata; no invented freshness date.
        match=re.search(r'<meta[^>]+(?:name|property)="govuk:updated-at"[^>]+content="([^"]+)"',html)
        report["source_updated_at"]=match.group(1) if match else None
        catalog=json.loads(pathlib.Path("data/countries.json").read_text())
        meta=next(c for c in catalog["countries"] if c["id"]=="cyprus")
        archive=pathlib.Path(meta["path"]).read_bytes()
        assert hashlib.sha256(archive).hexdigest()==meta["archive_sha256"]
        data=gzip.decompress(archive)
        assert hashlib.sha256(data).hexdigest()==meta["sha256"]
        with tempfile.TemporaryDirectory() as tmp:
            path=pathlib.Path(tmp)/"cyprus.sqlite";path.write_bytes(data)
            with sqlite3.connect("file:"+str(path)+"?mode=ro",uri=True) as db:
                db.row_factory=sqlite3.Row
                mapped=[dict(r) for r in db.execute("SELECT id,name,phone,lat,lon,location_quality FROM places WHERE category IN ('hospital','clinic')")]
        evidence=json.loads(pathlib.Path("test-lab/gesy-provider-evidence.json").read_text())["entries"]
        by_name={key(e["name"]):e for e in evidence}
        assert len(by_name)==len(evidence)
        assert all(e["hio_contract_verified"] is False for e in evidence)
        reviewed=review(rows,mapped)
        for row in reviewed:
            row["provider_site_evidence"]=by_name.get(key(row["name"]))
        report["candidates"]=reviewed
        report["with_provider_site_evidence"]=sum(row["provider_site_evidence"] is not None for row in reviewed)
        report["provider_inpatient_statement_count"]=sum(
            (row["provider_site_evidence"] or {}).get("evidence")=="provider_describes_inpatient_participation"
            for row in reviewed)
        report["unmatched_provider_evidence"]=[e["name"] for e in evidence if key(e["name"]) not in {key(r["name"]) for r in reviewed}]
        report["candidate_count"]=len(rows)
        report["with_map_candidates"]=sum(bool(r["map_candidates"]) for r in rows)
    except Exception as exc:
        report["error"]=str(exc)
    pathlib.Path("gesy-secondary-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("GESY_SECONDARY_REVIEW "+json.dumps({k:v for k,v in report.items() if k!="candidates"},ensure_ascii=False))
if __name__=="__main__":main()
