"""Minimal SUMO + TraCI smoke test.

Launch sumo-gui, connect via TraCI, step a few seconds, read edge state,
disconnect. Run from repo root with the traffic venv.
"""

import os
import sys

try:
    import traci
except ImportError:
    print("traci not installed. Activate the venv and pip install -r requirements.txt")
    sys.exit(1)

SUMO_BINARY = "sumo-gui"
CONFIG = os.environ.get("SUMO_CONFIG", "sumo/network.sumocfg")
STEPS = 10


def main():
    if not os.path.exists(CONFIG):
        print(f"SUMO config not found: {CONFIG}")
        print("Build a SUMO network first (netconvert / sumo-gui).")
        sys.exit(0)

    traci.start([SUMO_BINARY, "-c", CONFIG])
    try:
        for _ in range(STEPS):
            traci.simulationStep()
            edge_ids = traci.edge.getIDList()
            for eid in edge_ids[:5]:
                veh = traci.edge.getLastStepVehicleNumber(eid)
                speed = traci.edge.getLastStepMeanSpeed(eid)
                print(f"edge={eid} vehicles={veh} mean_speed={speed:.2f}")
            print("---")
    finally:
        traci.close(False)
    print("Smoke test complete.")


if __name__ == "__main__":
    main()
