# EC2 Deployment & Operations Instructions — ATSC Algorithm

This file is the single source of truth for provisioning, configuring, running, and maintaining the Adaptive Traffic Signal Control (ATSC) system on Amazon EC2.

---

## 1. Which EC2 to Use

**Recommended instance:** `t3.medium` (2 vCPU, 8 GiB RAM) — minimum for SUMO-GUI + TraCI + xRDP.

| Parameter | Value |
|-----------|-------|
| AMI | Ubuntu Server 22.04 LTS (HVM) |
| Instance type | `t3.medium` (min) / `t3.large` (recommended for GUI) |
| Storage | 30 GiB gp3 |
| Key pair | Your existing EC2 key pair (for SSH) |

**Security group (inbound rules):**

| Port | Protocol | Source | Purpose |
|------|----------|--------|---------|
| 22 | TCP | Your IP | SSH |
| 3389 | TCP | Your IP | RDP (xRDP desktop) |

---

## 2. Template to Follow

Use the cloud-init user-data template at:

```
cloud-init/user-data.txt
```

This is an AWS cloud-init script that runs on first boot. Pass it as **User data** when launching the EC2 instance. It installs:

- SUMO + SUMO tools + TraCI
- Python 3 + venv + `traci`, `sumolib`, `numpy`, `pyyaml`
- XFCE4 desktop + xRDP (for RDP access)
- `SUMO_HOME` and `TRAFFIC_VENV` environment variables

**How to use:** When launching the instance in the EC2 console, scroll to **Advanced details** → **User data** and paste the entire contents of `cloud-init/user-data.txt`.

---

## 3. RDP Setup

The cloud-init template installs and configures xRDP automatically:

- **Port:** 3389 (must be open in security group)
- **Desktop:** XFCE4
- **Username:** `ubuntu`
- **Password:** None by default — set one via SSH first if RDP prompts for it:
  ```bash
  ssh -i your-key.pem ubuntu@<ec2-public-ip>
  sudo passwd ubuntu
  ```

**Connect:**
1. Wait ~2–3 minutes after launch for cloud-init to finish.
2. Get the instance's public IPv4 DNS / IP from the EC2 console.
3. Open your RDP client (Windows Remote Desktop Connection, Remmina, etc.).
4. Connect to `<public-ip>:3389`.
5. Log in as `ubuntu` with the password you set.

---

## 4. System Setup & SUMO Install Scripts

All automation lives under `cloud-init/` and `scripts/`.

| File | Purpose |
|------|---------|
| `cloud-init/user-data.txt` | First-boot EC2 provisioning (SUMO, TraCI, Python, xRDP) |
| `cloud-init/SETUP.md` | Step-by-step EC2 launch + RDP instructions |
| `scripts/download_osm_india.py` | Downloads OSM map extract for an Indian city via Overpass API |
| `scripts/build_india_net.sh` | Converts OSM → SUMO `net.xml` via netconvert (Indian-tuned flags) |
| `scripts/generate_trips.py` | Generates passenger-vehicle trips/routes (buses excluded) |
| `scripts/patch_network.py` | Patches net.xml: lane-changing freedom, Indian lane widths/speeds, removes buses |
| `scripts/validate_india_net.py` | Validates net.xml loads in SUMO; checks edges/junctions/TLS/no buses |
| `scripts/build_india_pipeline.sh` | End-to-end pipeline: OSM → net → trips → patch → validate |
| `scripts/traci_smoke_test.py` | Minimal SUMO + TraCI smoke test |

**Build the SUMO network (run inside the EC2 RDP session):**

```bash
cd /home/ubuntu/kartikeya
bash scripts/build_india_pipeline.sh
```

This produces:
- `sumo/india_network.net.xml` — road network
- `sumo/india_trips.rou.xml` — vehicle routes (no buses)
- `sumo/india_network.sumocfg` — SUMO configuration

**Validate:**

```bash
python scripts/validate_india_net.py --net sumo/india_network.net.xml --rou sumo/india_trips.rou.xml
```

---

## 5. How to Launch the Program / Code

### 5.1 Prerequisites (inside EC2 RDP session)

The cloud-init template already created a Python virtual environment at:
```
/home/ubuntu/traffic-venv/bin/python
```

Activate it:
```bash
source /home/ubuntu/traffic-venv/bin/activate
export SUMO_HOME=/usr/share/sumo
```

### 5.2 Deploy the Code

Clone the repo (or copy it over via RDP shared folder / git):

```bash
cd /home/ubuntu
git clone https://github.com/Himanshu-Verma-git/kartikeya.git
cd kartikeya
git checkout integration/atsc-algorithm
```

### 5.3 Run Unit Tests

From the repo root:
```bash
source /home/ubuntu/traffic-venv/bin/activate
python tests/test_config_loader.py
python tests/test_priority_engine.py
python tests/test_priority_engine_extended.py
python tests/test_propagation.py
python tests/test_planner.py
python tests/test_data_ingestion.py
python tests/test_control_loop.py
python tests/test_executor.py
python tests/test_degraded_operation.py
```

All tests should print `... tests passed.`

### 5.4 Run the TraCI Smoke Test

Verifies SUMO + TraCI integration end-to-end:
```bash
source /home/ubuntu/traffic-venv/bin/activate
export SUMO_CONFIG=sumo/india_network.sumocfg
python scripts/traci_smoke_test.py
```

Expected output: edge vehicle counts and mean speeds printed for 10 simulation steps, then `Smoke test complete.`

### 5.5 Run the Control Loop (Algorithm)

Runs one intersection node's 30-second rolling-horizon planning cycle:
```bash
source /home/ubuntu/traffic-venv/bin/activate
python src/control_loop.py central_avenue_main_st
```

By default it runs 1 cycle and exits. For continuous operation, modify the `steps` argument in `control_loop.py` or loop externally.

### 5.6 Module Overview

| Module | Responsibility |
|--------|----------------|
| `src/models.py` | Core data structures: Edge, Node, Plan, NeighbourPlan, GreenWindow, NetworkGraph |
| `src/config_loader.py` | Loads `network.yaml` + per-intersection YAML; builds graph |
| `src/priority_engine.py` | Modular weighted-sum edge priority computation |
| `src/planner.py` | Greedy priority-based edge scheduler (conflict matrix, clearance, min/max green) |
| `src/propagation.py` | BFS layer computation, planning order, neighbour plan exchange |
| `src/data_ingestion.py` | TraCI state reader (per-edge traffic state) |
| `src/executor.py` | TraCI signal issuance + overlap state machine |
| `src/control_loop.py` | Rolling-horizon orchestrator (ingest → priority → plan → publish → execute) |

### 5.7 Configuration Files

| File | Purpose |
|------|---------|
| `network.yaml` | Nodes, edges, layers, root designation (`root: true`) |
| `config/intersections/<id>.yaml` | Per-intersection: conflict matrix, min/max green, clearance, priority weights |
| `sumo/india_network.sumocfg` | SUMO simulation configuration |

---

## 6. Git Workflow (Commits & Pushes)

All work is on the `integration/atsc-algorithm` branch. To commit and push changes:

```bash
# Stage changes
git add <changed-files>

# Commit
git commit -m "type: descriptive message"

# Push to origin
git push origin integration/atsc-algorithm
```

**Commit message convention:** `type: description` where type is one of `feat`, `fix`, `test`, `docs`, `chore`, `refactor`.

### Current Status

- Branch `integration/atsc-algorithm` is pushed to `origin` (GitHub).
- All 10 GitHub tickets are closed with the `ready-for-agent` label.
- Working tree is clean (only untracked `__pycache__` directories, which are not committed).

---

## 7. Troubleshooting

| Symptom | Fix |
|---------|-----|
| RDP black/blank screen | `sudo systemctl restart xrdp` inside the EC2 session |
| `traci` import fails | Activate venv: `source /home/ubuntu/traffic-venv/bin/activate` |
| `SUMO_HOME` missing | `export SUMO_HOME=/usr/share/sumo` |
| RDP port not reachable | Check security group inbound rule for port 3389 |
| SUMO config not found | Run `bash scripts/build_india_pipeline.sh` first to generate `sumo/` files |
| Tests fail with ModuleNotFoundError | Run from repo root with `src` on `sys.path`, or `cd src && python ../tests/<test>.py` |

---

## 8. Repository Structure (relevant paths)

```
kartikeya/
├── cloud-init/user-data.txt        # EC2 provisioning template
├── cloud-init/SETUP.md             # EC2 launch + RDP steps
├── docs/EC2_DEPLOYMENT_INSTRUCTIONS.md  # this file
├── docs/spec/atsc-algorithm.md     # full algorithm specification
├── docs/adr/0001-*.md              # architectural decisions
├── GLOSSARY.md                     # domain vocabulary
├── network.yaml                    # network topology + root flag
├── config/intersections/*.yaml     # per-intersection config
├── src/                            # algorithm source (8 modules)
├── scripts/                        # SUMO pipeline + smoke test
├── sumo/                           # SUMO network outputs (generated)
└── tests/                          # unit tests (8 test modules)
```
