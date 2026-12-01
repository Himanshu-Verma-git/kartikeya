"""Generate SUMO trips/routes for the Indian network, excluding buses.

Produces passenger-vehicle demand (cars, 2-wheelers, auto-rickshaws) with
lane-changing freedom. Run after build_india_net.sh.

Usage:
    python scripts/generate_trips.py -n sumo/india_network.net.xml -r sumo/india_trips.rou.xml
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# Vehicle classes permitted (bus/coach excluded)
VEHICLE_CLASSES = ["passenger", "motorcycle", "autorickshaw"]


def main():
    parser = argparse.ArgumentParser(description="Generate SUMO trips without buses")
    parser.add_argument("-n", "--net-file", required=True, help="SUMO net.xml")
    parser.add_argument("-r", "--route-file", required=True, help="Output .rou.xml")
    parser.add_argument("-e", "--end-time", type=int, default=3600, help="Simulation end (s)")
    parser.add_argument("--period", type=float, default=1.0, help="Departure period (s)")
    parser.add_argument("--fringe-factor", type=int, default=5,
                        help="randomTrips fringe factor")
    args = parser.parse_args()

    sumo_home = "/usr/share/sumo"
    random_trips = f"{sumo_home}/tools/randomTrips.py"

    if not Path(random_trips).exists():
        # Try locating via SUMO_HOME env
        import os
        sumo_home = os.environ.get("SUMO_HOME", "/usr/share/sumo")
        random_trips = f"{sumo_home}/tools/randomTrips.py"

    cmd = [
        "python", random_trips,
        "-n", args.net_file,
        "-r", args.route_file,
        "-e", str(args.end_time),
        "--period", str(args.period),
        "--fringe-factor", str(args.fringe_factor),
        "--random",
        "--random-depart",
        "--allow-fringe",
        "--validate",
    ]

    print("Generating trips (passenger vehicles only, no buses) ...")
    subprocess.run(cmd, check=True)

    # Post-process: strip any bus vType/vehicle entries that randomTrips may have emitted
    _strip_buses(args.route_file)

    print(f"Routes written to {args.route_file}")


def _strip_buses(route_file: str) -> None:
    """Remove bus-typed vehicles and vTypes from the route file."""
    path = Path(route_file)
    if not path.exists():
        return

    text = path.read_text(encoding="utf-8")

    # Remove <vType id="...bus..."> ... </vType> blocks
    import re
    text = re.sub(
        r'<vType[^>]*id="[^"]*bus[^"]*"[^>]*/>\s*',
        '', text, flags=re.IGNORECASE
    )
    text = re.sub(
        r'<vType[^>]*id="[^"]*coach[^"]*"[^>]*/>\s*',
        '', text, flags=re.IGNORECASE
    )

    # Remove <vehicle ... type="...bus..." .../> entries
    lines = text.splitlines()
    kept = []
    skip_next = False
    for line in lines:
        if skip_next:
            skip_next = False
            continue
        low = line.lower()
        if ('type=' in low and any(k in low for k in ['bus', 'coach'])) or \
           low.count('bus') > 0 and '<vehicle' in low:
            continue
        kept.append(line)

    path.write_text("\n".join(kept) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
