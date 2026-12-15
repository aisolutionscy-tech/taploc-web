#!/usr/bin/env python3
"""Read-only, bounded public INSPIRE API capability check. No user locations."""
import json, pathlib, urllib.parse, urllib.request, xml.etree.ElementTree as ET
ROOT="https://eservices.dls.moi.gov.cy/inspire/rest/services/INSPIRE/AD_Addresses/MapServer"
def get(url,params):
    req=urllib.request.Request(url+"?"+urllib.parse.urlencode(params),headers={"User-Agent":"TapLoc-OpenData-Research/1.0"})
    with urllib.request.urlopen(req,timeout=15) as response:
        payload=response.read(2_000_001)
        if len(payload)>2_000_000:raise ValueError("Response exceeds probe size")
        return payload
def rest(layer,**params):
    data=json.loads(get(ROOT+"/"+str(layer)+"/query",{"f":"json","where":"1=1",**params}))
    if data.get("error"):raise ValueError(str(data["error"]))
    return data
report={"source":ROOT,"rest":{},"wfs":{}}
for layer in (0,2,3,4,8,10):
    try:
        data=rest(layer,returnCountOnly="true")
        report["rest"][str(layer)]={"count":data.get("count")}
        if layer==10:
            sample=rest(layer,outFields="ORIGIN,DESTINATION,ORIGIN_PRIMARYKEY,DESTINATION_FOREIGNKEY",returnGeometry="false",resultRecordCount=20)
            report["rest"][str(layer)]["relationships"]=[x["attributes"] for x in sample.get("features",[])]
    except Exception as e:
        report["rest"][str(layer)]={"error":type(e).__name__+": "+str(e)}
wfs=ROOT+"/exts/InspireFeatureDownload/service"
try:
    xml=ET.fromstring(get(wfs,{"service":"WFS","request":"GetCapabilities","version":"2.0.0"}))
    names=[x.text for f in xml.iter() if f.tag.split("}")[-1]=="FeatureType" for x in f if x.tag.split("}")[-1]=="Name" and x.text]
    report["wfs"]["feature_types"]=names
    address=next((x for x in names if x.split(":")[-1].lower()=="address"),None)
    if address:
        sample=ET.fromstring(get(wfs,{"service":"WFS","version":"2.0.0","request":"GetFeature","typeNames":address,"count":1}))
        report["wfs"]["sample_root"]=sample.tag
        report["wfs"]["number_returned"]=sample.attrib.get("numberReturned")
        report["wfs"]["sample_element_names"]=sorted({x.tag.split("}")[-1] for x in sample.iter()})
except Exception as e:
    report["wfs"]["error"]=type(e).__name__+": "+str(e)
# Resolve the actual locator/position schema using a small bounded sample.
# Do not store or publish the entire national address directory.
try:
    raw=rest(0,outFields="IFCID,RID,specification",returnGeometry="true",outSR=4326,resultRecordCount=5)
    sample=[]
    for feature in raw.get("features",[])[:5]:
        rid=feature.get("attributes",{}).get("RID")
        if not isinstance(rid,int):continue
        row={"address_rid":rid,"position":feature}
        loc=rest(6,where=f"RID={rid}",outFields="IFCID,RID,level_,withinScopeOf",returnGeometry="false",resultRecordCount=20)
        row["locators"]=loc.get("features",[])
        for locator in row["locators"]:
            lid=locator.get("attributes",{}).get("IFCID")
            if not isinstance(lid,int):continue
            locator["designators"]=rest(3,where=f"RID={lid}",outFields="IFCID,RID,designator,type_",returnGeometry="false",resultRecordCount=20).get("features",[])
            names=rest(5,where=f"RID={lid}",outFields="IFCID,RID,type_",returnGeometry="false",resultRecordCount=20).get("features",[])
            for name in names:
                nid=name.get("attributes",{}).get("IFCID")
                if isinstance(nid,int):
                    name["texts"]=rest(4,where=f"RID={nid}",outFields="IFCID,RID,name",returnGeometry="false",resultRecordCount=20).get("features",[])
            locator["names"]=names
        sample.append(row)
    report["joined_address_sample"]=sample
except Exception as e:
    report["join_probe_error"]=type(e).__name__+": "+str(e)
pathlib.Path("official-address-probe.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
# Metadata alone is not evidence that address records can be downloaded.
print("Data access confirmed:",any(isinstance(v.get("count"),int) and v["count"]>0 for v in report["rest"].values()) or report["wfs"].get("number_returned")=="1")
