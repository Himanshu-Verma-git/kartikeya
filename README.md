# Adaptive Traffic Signal Control System

Hierarchical, distributed, network-coordinated adaptive traffic signal control
based on rolling-horizon optimization and dynamic edge-level prioritization.
Built for practical deployment in India, tested in SUMO with TraCI.

## Architecture summary (decisions recorded in docs/adr/0001-*.md)

- **Control unit:** SUMO edge level (one directional road of one or more lanes).
- **Network:** root-based hierarchy; root fixed, layers by BFS from root.
- **Propagation:** async best-effort per layer; stale neighbour plans OK (60s TTL); 25% overlap between current and new plan.
- **Horizon/cadence:** 1-minute plans, replanned every 30 seconds.
- **Scheduler:** greedy priority-based edge scheduler; conflict matrix + clearance + min/max green enforced.
- **Priority:** modular weighted sum of normalized edge factors (configurable).
- **SUMO:** TraCI for per-cycle signal control and state reading.
- **Pedestrians:** not yet included.

## Repo layout

See PROJECT_STRUCTURE.md.

## Local development

```bash
# Create venv
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Build a SUMO network (netconvert / sumo-gui) into sumo/network.net.xml
# then create sumo/network.sumocfg

# Smoke test (needs a valid SUMO config)
export SUMO_HOME=/usr/share/sumo
python scripts/traci_smoke_test.py

# Run one planning cycle for the root node (no SUMO needed for unit behavior)
python src/control_loop.py central_avenue_main_st
```

## EC2 deployment (SUMO + TraCI + xRDP)

See cloud-init/SETUP.md. Pass cloud-init/user-data.txt as EC2 user data,
connect via RDP on port 3389, then run the smoke test inside the desktop.

## Testing

```bash
pytest tests/
```

## Out of scope (v1)

- Pedestrian demand modeling.
- Local-search improvement pass on the greedy scheduler.
- Real inter-node network messaging (neighbour plans shared in-process).
