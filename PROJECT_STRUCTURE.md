# Project Structure

```
kartikeya/
├── GLOSSARY.md
├── AGENTS.md
├── README.md
├── requirements.txt
├── network.yaml                     # nodes, edges, layers, root flag
├── cloud-init/
│   ├── user-data.txt                # EC2 user data (SUMO, TraCI, xRDP)
│   └── SETUP.md                     # EC2 launch + RDP instructions
├── docs/
│   └── adr/
│       └── 0001-adaptive-traffic-signal-control.md
├── config/
│   └── intersections/
│       └── <intersection_id>.yaml   # conflict matrix, defaults, priority weights
├── src/
│   ├── __init__.py
│   ├── data_ingestion.py            # sensor/SUMO -> traffic state per edge
│   ├── priority_engine.py           # modular edge-priority score
│   ├── planner.py                   # greedy edge scheduler -> plan
│   ├── propagation.py               # BFS layers, publish/consume neighbour plans
│   ├── executor.py                  # TraCI signal issuance, overlap state machine
│   ├── models.py                    # Edge, Node, Plan, NeighbourPlan, NetworkGraph
│   └── config_loader.py             # network.yaml + per-intersection YAML
├── scripts/
│   └── traci_smoke_test.py          # minimal SUMO + TraCI smoke test
├── sumo/
│   └── network.net.xml              # SUMO network (to be built)
│   └── network.sumocfg              # SUMO config (to be built)
└── tests/
    └── test_priority_engine.py
```
