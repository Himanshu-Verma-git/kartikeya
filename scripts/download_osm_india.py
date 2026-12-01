"""Download OpenStreetMap extract for an Indian city region via Overpass API.

Usage:
    python scripts/download_osm_india.py --city mumbai --out sumo/mumbai.osm

Default bbox: Mumbai Kala Ghoda / Fort (dense urban, signalized junctions).
Edit CITY_BBOXES to add Delhi, Bangalore, etc.
"""

from __future__ import annotations

import argparse
import sys

try:
    import requests
except ImportError:
    requests = None


# [min_lon, min_lat, max_lon, max_lat]
CITY_BBOXES = {
    "mumbai_kg": [72.8300, 18.9280, 72.8390, 18.9340],   # Kala Ghoda, Fort
    "mumbai": [72.8200, 18.9000, 72.8900, 18.9700],       # South Mumbai broader
    "delhi_cp": [77.2150, 28.6150, 77.2400, 28.6300],     # Connaught Place
    "bangalore_mg": [77.5900, 12.9600, 77.6200, 12.9900], # MG Road area
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def download_osm(bbox, out_path):
    if requests is None:
        print("requests not installed. pip install requests")
        sys.exit(1)

    min_lon, min_lat, max_lon, max_lat = bbox
    # Query all ways and nodes for roads + traffic signals within bbox
    query = f"""
    [out:xml][timeout:60];
    (
      way["highway"]({min_lat},{min_lon},{max_lat},{max_lon});
      node["highway"="traffic_signals"]({min_lat},{min_lon},{max_lat},{max_lon});
    );
    out body;
    >;
    out skel qt;
    """

    print(f"Querying Overpass for bbox {bbox} ...")
    resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=120)
    resp.raise_for_status()

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(resp.text)

    print(f"Saved OSM extract to {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Download OSM extract for an Indian city")
    parser.add_argument("--city", choices=list(CITY_BBOXES.keys()), default="mumbai_kg",
                        help="City region to download")
    parser.add_argument("--out", default="sumo/mumbai.osm", help="Output .osm path")
    parser.add_argument("--bbox", help="Custom bbox 'min_lon,min_lat,max_lon,max_lat'")
    args = parser.parse_args()

    if args.bbox:
        bbox = [float(x) for x in args.bbox.split(",")]
    else:
        bbox = CITY_BBOXES[args.city]

    download_osm(bbox, args.out)


if __name__ == "__main__":
    main()
