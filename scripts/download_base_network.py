#!/usr/bin/env python3
"""
Download a complete, verified SUMO network from LibSignal (grid4x4 - German urban grid).
This serves as the base network which will be remodeled for Indian road conditions.

Downloaded files:
  - grid4x4.net.xml    - Road network (nodes, edges, lanes, connections)
  - grid4x4.rou.xml    - Routes and vehicle trips
  - grid4x4.sumocfg    - SUMO simulation configuration
  - grid4x4.nod.xml    - Plain node definitions
  - grid4x4.edg.xml    - Plain edge definitions
  - grid4x4.con.xml    - Connection definitions
  - grid4x4.tll.xml    - Traffic light logic

Source: https://github.com/sal0-h/LibSignal (data/raw_data/grid4x4/)
"""

from __future__ import annotations

import os
import sys

try:
    import requests
except ImportError:
    print("ERROR: 'requests' not installed. Run: pip install requests")
    sys.exit(1)

BASE_URL = "https://raw.githubusercontent.com/sal0-h/LibSignal/master/data/raw_data/grid4x4"

FILES = [
    "grid4x4.net.xml",
    "grid4x4.rou.xml",
    "grid4x4.sumocfg",
    "grid4x4.nod.xml",
    "grid4x4.edg.xml",
    "grid4x4.con.xml",
    "grid4x4.tll.xml",
]


def download_file(filename: str, out_dir: str) -> str:
    url = f"{BASE_URL}/{filename}"
    out_path = os.path.join(out_dir, filename)
    print(f"Downloading {filename} ...")
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(resp.content)
    print(f"  Saved: {out_path} ({len(resp.content)} bytes)")
    return out_path


def main():
    out_dir = os.path.join("sumo", "base_network")
    os.makedirs(out_dir, exist_ok=True)

    print(f"Base network directory: {os.path.abspath(out_dir)}")
    print()

    for fname in FILES:
        download_file(fname, out_dir)

    # Also download shared vehicle types
    vtypes_url = "https://raw.githubusercontent.com/sal0-h/LibSignal/master/data/raw_data/vTypes_mixed.add.xml"
    vtypes_path = os.path.join(out_dir, "vTypes_mixed.add.xml")
    print(f"Downloading vTypes_mixed.add.xml ...")
    resp = requests.get(vtypes_url, timeout=120)
    resp.raise_for_status()
    with open(vtypes_path, "wb") as f:
        f.write(resp.content)
    print(f"  Saved: {vtypes_path} ({len(resp.content)} bytes)")

    print()
    print("Base network download complete.")
    print(f"All files in: {os.path.abspath(out_dir)}")


if __name__ == "__main__":
    main()
