"""Minimal SUMO + TraCI smoke test.

Launches sumo-gui (with Xvfb if no display), connects via TraCI, steps a few
seconds, reads edge state, disconnects. Run from repo root with the traffic venv.

Set SUMO_BINARY=sumo to run headless without a GUI.
Set SUMO_CONFIG to point at a different .sumocfg file.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys

try:
    import traci
except ImportError:
    print("traci not installed. Activate the venv and pip install -r requirements.txt")
    sys.exit(1)

SUMO_BINARY = os.environ.get("SUMO_BINARY", "sumo-gui")
CONFIG = os.environ.get("SUMO_CONFIG", "sumo/india_network/india_network.sumocfg")
STEPS = int(os.environ.get("SUMO_STEPS", "10"))
XVFB_DISPLAY = ":99"


def _ensure_display() -> Optional[subprocess.Popen]:
    """Start Xvfb if no DISPLAY is set and we need a GUI."""
    if os.environ.get("DISPLAY"):
        return None
    if SUMO_BINARY != "sumo-gui":
        # Headless binary doesn't need a display
        return None
    try:
        proc = subprocess.Popen(
            ["Xvfb", XVFB_DISPLAY, "-screen", "0", "1024x768x24"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.environ["DISPLAY"] = XVFB_DISPLAY
        return proc
    except FileNotFoundError:
        print("WARNING: Xvfb not found; falling back to headless `sumo`")
        return None


def main():
    xvfb_proc = _ensure_display()

    if not os.path.exists(CONFIG):
        print(f"SUMO config not found: {CONFIG}")
        print("Build a SUMO network first: bash scripts/build_indian_pipeline.sh")
        if xvfb_proc is not None:
            xvfb_proc.terminate()
        sys.exit(1)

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
        if xvfb_proc is not None:
            try:
                xvfb_proc.send_signal(signal.SIGTERM)
                xvfb_proc.wait(timeout=5)
            except Exception:
                try:
                    xvfb_proc.kill()
                except Exception:
                    pass
    print("Smoke test complete.")


if __name__ == "__main__":
    main()
