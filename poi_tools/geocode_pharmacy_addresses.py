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
    drop={"λεωφ","λεωφορος","οδός","οδος","οδου","street","avenue","ave","str"}
    return " ".join(w for w in words if w not in drop)

def split_address(raw):
    parts=[s.strip() for s in (raw or "").split(",") if s.strip()]
    if len(parts)<2:return None
    local=normalize(parts[-1])
    address=normalize(",".join(parts[:-1]))
    m=re.search(r"(?<!\d)(\d{1,4}[α-ωa-z]?)(?!\d)",address)
    if not m:return None
    number=m.group(1)
    street=normalize(address[:m.start()])
    if not street or not local:return None
    return street,number,local

def coordinates_valid(lat,lon):
    return 34<=lat<=36 and 31<=lon<=35 and math.isfinite(lat) and math.isfinite(lon)

def haversine(a,b,c,d):
    x=math.radians(c-a);y=math.radians(d-b)
    h=math.sin(x/2)**2+math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(y/2)**2
    return 12742017.6*math.asin(min(1,math.sqrt(max(0,h))))

def match_registry(rows,points):
    matched={};reasons=defaultdict(int)
    by_address=defaultdict(list)
    for p in points:
        key=(normalize(p["street"]),normalize(p["number"]))
        if all(key):by_address[key].append(p)
    for record in rows:
        reg=str(record["registration"])
        parsed=split_address(record["address"])
        if parsed is None:reasons["unparseable"]+=1;continue
        street,number,local=parsed
        choices=by_address.get((street,number),[])
        if not choices:reasons["no_street_number"]+=1;continue
        # Exact locality takes priority. If OSM lacks locality, use the
        # municipality-centroid as a coarse safety fence only, never as output.
        exact=[p for p in choices if normalize(p.get("locality"))==local]
        known_localities={normalize(p.get("locality")) for p in choices if p.get("locality")}
        if exact:
            choices=exact
        elif known_localities:
            reasons["locality_mismatch"]+=1;continue
        else:
            approximate=(record.get("lat"),record.get("lon"))
            if all(x is not None for x in approximate):
                choices=[p for p in choices if haversine(
                    float(approximate[0]),float(approximate[1]),
                    p["lat"],p["lon"])<=6000]
        distinct={(round(p["lat"],6),round(p["lon"],6)) for p in choices}
        if len(distinct)!=1:reasons["ambiguous_or_no_candidate"]+=1;continue
        p=choices[0]
        matched[reg]={"lat":p["lat"],"lon":p["lon"],
                      "quality":"address_point","source":"osm-address",
                      "osm_id":p["id"],"street":street,"number":number,"locality":local}
    return matched,dict(reasons)

def scan_pbf(path,desired):
    import osmium
    points=[]
    class Handler(osmium.SimpleHandler):
        def collect(self,kind,obj):
            tags={k:v for k,v in obj.tags}
            street=tags.get("addr:street") or tags.get("addr:place") or ""
            number=tags.get("addr:housenumber") or ""
            key=(normalize(street),normalize(number))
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
        "reasons":reasons,"matches":matches}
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
