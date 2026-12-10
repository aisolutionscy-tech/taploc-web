#!/usr/bin/env python3
"""Preserve concurrently published country entries when publishing new packs.

Only the explicitly selected country IDs may be taken from this build.
Unrelated countries always come from the latest published remote catalog.
"""
import argparse
import json
from pathlib import Path


def merged_catalog(remote, local, updated):
    if remote.get("schema_version") != 1 or local.get("schema_version") != 1:
        raise ValueError("Unsupported country catalog schema")
    remote_items = {x["id"]: x for x in remote["countries"]}
    local_items = {x["id"]: x for x in local["countries"]}
    if len(remote_items) != len(remote["countries"]):
        raise ValueError("Duplicate countries in remote catalog")
    if len(local_items) != len(local["countries"]):
        raise ValueError("Duplicate countries in local catalog")
    selected = set(updated)
    if not selected or not selected <= local_items.keys():
        raise ValueError("Selected countries missing from local catalog")
    for identifier in selected:
        remote_items[identifier] = local_items[identifier]
    result = dict(remote)
    result["countries"] = sorted(remote_items.values(), key=lambda x: x["name"])
    result["updated_at"] = local.get("updated_at", remote.get("updated_at"))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", required=True, type=Path)
    parser.add_argument("--local", required=True, type=Path)
    parser.add_argument("--updated", required=True, nargs="+")
    args = parser.parse_args()
    remote = json.loads(args.remote.read_text(encoding="utf-8"))
    local = json.loads(args.local.read_text(encoding="utf-8"))
    result = merged_catalog(remote, local, args.updated)
    args.local.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")


if __name__ == "__main__":
    main()
