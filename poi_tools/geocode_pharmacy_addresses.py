#!/usr/bin/env python3
"""Geocode registered Cyprus pharmacies against address-tagged OSM objects.

Offline, one PBF scan, zero public Nominatim calls. Only exact street number
and street identity, plus compatible municipality or a unique nearby address
point, are accepted. Never assign a municipality centroid as shop coordinates.
"""
import argparse,csv,json,math,re,sqlite3,unicodedata
from collections import defaultdict
from pathlib import Path

def normalize(value):
    v=unicodedata.normalize("NFD",(value or "").casefold())
    v="".join(x for x in v if unicodedata.category(x)!="Mn")
    v=re.sub(r"[^a-zα-ω0-9]+"," ",v)
    words=v.split()
    drop={"λεωφ","λεωφοροσ","λεωφορο","λεωφορου","οδοσ","οδου","street","avenue","ave","str"}
    return " ".join(w for w in words if w not in drop)

def street_key(raw):
    words=normalize(raw).split()
    if words and words[0] in ("αρχ","αρχιεπ"):
        words[0]="αρχιεπισκοπου"
    # Makarios III is written with Greek ordinal, Greek or Latin Roman III.
    for i in range(1,len(words)):
        if words[i-1]=="μακαριου" and words[i] in ("γ","ιιι","iii"):
            words[i]="iii"
    return " ".join(words)

def house_number(raw):
    # Never reduce ranges, compound addresses or a shop number to a house number.
    s=unicodedata.normalize("NFD",(raw or "").strip().casefold())
    s="".join(c for c in s if unicodedata.category(c)!="Mn")
    s=re.sub(r"^(?:αρ\.|αριθ\.|no\.)\s*","",s)
    m=re.fullmatch(r"([0-9]{1,4})\s*([a-zα-ω]{0,2})",s)
    if not m or m.group(2) in ("ησ","ου","οσ","th","nd","rd","st"):return None
    # A and B have unambiguous Greek/Latin-script equivalents. Do not equate
    # Greek gamma with either C or G (both transliterations appear in sources).
    suffix=m.group(2).translate(str.maketrans({"α":"a","β":"b"}))
    return m.group(1)+suffix

def split_address(raw):
    parts=[s.strip() for s in (raw or "").split(",") if s.strip()]
    if len(parts)<2:return None
    local=normalize(parts[-1])
    fields=parts[:-1]
    if len(fields)>1 and normalize(fields[0])==local:
        fields=fields[1:]
    if not fields or not local:return None
    first=fields[0]
    # Recover explicit punctuation boundaries without guessing where an
    # unseparated street name ends.
    first=re.sub(r"(?<=[΄'’‘])(?=\d)"," ",first)
    first=re.sub(r"(?i)\b(?:αρ\.|αριθ\.|no\.)\s*(?=\d)","",first)
    # Numbered street names such as 25ης Μαρτίου and 28ης Οκτωβρίου are
    # not building numbers. Only a terminal number in the street field counts.
    if re.search(r"\d\s*[-–—/]\s*\d",first):return None
    m=re.fullmatch(r"(.+?)\s+([0-9]{1,4}\s*[a-zA-Zα-ωΑ-Ω]{0,2})",first)
    if m:
        street,number=street_key(m.group(1)),house_number(m.group(2))
        if any(house_number(x) for x in fields[1:]):return None
    elif len(fields)>1 and (number:=house_number(fields[1])):
        street=street_key(first)
        if any(house_number(x) for x in fields[2:]):return None
    else:
        return None
    if (not street or not number or street.isdigit() or "&" in first
            or street.split()[-1] in ("shop","κατ","καταστημα","block","apt","διαμερισμα","unit")):return None
    return street,number,local

def coordinates_valid(lat,lon):
    return (isinstance(lat,(int,float)) and not isinstance(lat,bool)
            and isinstance(lon,(int,float)) and not isinstance(lon,bool)
            and math.isfinite(lat) and math.isfinite(lon) and 34<=lat<=36 and 31<=lon<=35)

def haversine(a,b,c,d):
    x=math.radians(c-a);y=math.radians(d-b)
    h=math.sin(x/2)**2+math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(y/2)**2
    return 12742017.6*math.asin(min(1,math.sqrt(max(0,h))))

def match_registry(rows,points):
    matched={};reasons=defaultdict(int)
    by_address=defaultdict(list)
    for p in points:
        key=(street_key(p.get("street")),house_number(p.get("number")))
        if all(key) and coordinates_valid(p.get("lat"),p.get("lon")):
            by_address[key].append(p)
    for record in rows:
        reg=str(record["registration"])
        parsed=split_address(record["address"])
        if parsed is None:reasons["unparseable"]+=1;continue
        street,number,local=parsed
        choices=by_address.get((street,number),[])
        if not choices:reasons["no_street_number"]+=1;continue
        anchor=(record.get("lat"),record.get("lon"))
        anchored=coordinates_valid(*anchor)
        exact=[p for p in choices if normalize(p.get("locality"))==local]
        known_localities={normalize(p.get("locality")) for p in choices if normalize(p.get("locality"))}
        if exact:
            choices=exact
            if anchored:
                choices=[p for p in choices if haversine(*anchor,p["lat"],p["lon"])<=6000]
        elif known_localities:
            reasons["locality_mismatch"]+=1;continue
        else:
            # A unique nationwide street number is not enough for an unlocated
            # pharmacy. Without an explicit locality require a close prior anchor.
            if not anchored:
                reasons["no_locality_evidence"]+=1;continue
            choices=[p for p in choices if haversine(*anchor,p["lat"],p["lon"])<=3000]
        distinct={(round(p["lat"],6),round(p["lon"],6)) for p in choices}
        if len(distinct)!=1:reasons["ambiguous_or_no_candidate"]+=1;continue
        p=sorted(choices,key=lambda p:(not p["id"].startswith("node/"),p["id"]))[0]
        matched[reg]={"lat":p["lat"],"lon":p["lon"],
                      "quality":"address_point","source":"osm-address",
                      "osm_id":p["id"],"street":street,"number":number,"locality":local,
                      "prior_quality":record.get("quality")}
    return matched,dict(reasons)

def scan_pbf(path,desired):
    import osmium
    points=[]
    class Handler(osmium.SimpleHandler):
        def collect(self,kind,obj):
            tags={k:v for k,v in obj.tags}
            street=tags.get("addr:street") or tags.get("addr:place") or ""
            number=tags.get("addr:housenumber") or ""
            key=(street_key(street),house_number(number))
            if key not in desired:return
            try:
                if kind=="node":
                    lat,lon=obj.location.lat,obj.location.lon
                elif kind=="way":
                    # Building or address-tagged closed way: use its coordinate
                    # centroid as an address-building approximation, never an
                    # entrance. Way node coordinates come from the PBF index.
                    if not (tags.get("building") or tags.get("addr:unit")
                            or tags.get("addr:place")):
                        return
                    if len(obj.nodes)<4 or obj.nodes[0].ref!=obj.nodes[-1].ref or tags.get("addr:interpolation"):
                        return
                    vertices=[(n.location.lat,n.location.lon)
                              for n in obj.nodes if n.location.valid()]
                    if len(vertices)<3 or len(vertices)!=len(obj.nodes):return
                    lat=sum(p[0] for p in vertices)/len(vertices)
                    lon=sum(p[1] for p in vertices)/len(vertices)
                else:
                    return
            except (ValueError,RuntimeError,AttributeError):return
            if not coordinates_valid(lat,lon):return
            local=(tags.get("addr:city") or tags.get("addr:town") or
                   tags.get("addr:village") or tags.get("addr:suburb") or
                   tags.get("is_in:city") or "")
            points.append(dict(id=kind+"/"+str(obj.id),street=street,
                number=number,locality=local,lat=lat,lon=lon))
        def node(self,obj):self.collect("node",obj)
        def way(self,obj):self.collect("way",obj)
        def relation(self,obj):pass
    Handler().apply_file(str(path),locations=True)
    return points

def run(dbpath,pbf,outpath):
    with sqlite3.connect(dbpath) as db:
        records=[dict(registration=str(r[0]),address=r[1],lat=r[2],lon=r[3],
                quality=r[4]) for r in db.execute(
            "SELECT registration,address,lat,lon,location_quality FROM pharmacy_registry")]
    desired={p[:2] for r in records if (p:=split_address(r["address"]))}
    points=scan_pbf(pbf,desired)
    matches,reasons=match_registry(records,points)
    payload={"source":"OpenStreetMap Cyprus Geofabrik address nodes",
        "registry_entries":len(records),"address_keys":len(desired),
        "osm_address_nodes":len(points),"matched":len(matches),
        "reasons":reasons,"matches":matches,
        "matched_unresolved":sum(m["prior_quality"] in ("approximate","unlocated") for m in matches.values()),
        "matched_existing_located":sum(m["prior_quality"] not in ("approximate","unlocated") for m in matches.values())}
    Path(outpath).write_text(json.dumps(payload,ensure_ascii=False,indent=2))
    print("REPORT",json.dumps({k:v for k,v in payload.items() if k!="matches"},ensure_ascii=False))
    for reg in ("758","1274"):
        print("EXAMPLE",reg,json.dumps(matches.get(reg),ensure_ascii=False))
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True);p.add_argument("--pbf",required=True)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    run(a.db,a.pbf,a.out)

