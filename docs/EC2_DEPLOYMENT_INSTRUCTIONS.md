# EC2 Deployment & Operations Instructions — ATSC Algorithm

This file is the single source of truth for provisioning, configuring, running, and maintaining the Adaptive Traffic Signal Control (ATSC) system on Amazon EC2.

---

## 1. Which EC2 to Use

**Recommended instance:** `t3.medium` (2 vCPU, 8 GiB RAM) — minimum for SUMO + TraCI + xRDP.

**GUI compatibility:** `t3.medium` is compatible with SUMO GUI for small networks (e.g. grid4x4 with 16 intersections). For larger networks or sustained simulation, use `t3.large` or `t3.xlarge` — `t3.medium` is burstable and CPU credits can deplete under sustained load.

| Parameter | Value |
|-----------|-------|
| AMI | Ubuntu Server 22.04 LTS (HVM) |
| Instance type | `t3.medium` (min) / `t3.large` (recommended for GUI) |
| Storage | 30 GiB gp3 |
| Key pair | Your existing EC2 key pair (for SSH) |

**GUI on headless EC2:** If no RDP session is active, SUMO GUI runs off-screen via **Xvfb** (virtual framebuffer), installed by cloud-init. Set `SUMO_BINARY=sumo` to run completely headless without any GUI.

**Security group (inbound rules):**

| Port | Protocol | Source | Purpose |
|------|----------|--------|---------|
| 22 | TCP | Your IP (or 0.0.0.0/0) | SSH with password auth |
| 3389 | TCP | Your IP (or 0.0.0.0/0) | RDP (xRDP desktop) |

> **Security note:** cloud-init sets the ubuntu password to `1234` and enables SSH password authentication. Opening ports to `0.0.0.0/0` allows access from anywhere. For production, restrict to your IP or use SSH keys.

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
- **Password:** `1234` (set by cloud-init; change after first login with `passwd`)

**Connect:**
1. Wait ~2–3 minutes after launch for cloud-init to finish.
2. Get the instance's public IPv4 DNS / IP from the EC2 console.
3. Open your RDP client (Windows Remote Desktop Connection, Remmina, etc.).
4. Connect to `<public-ip>:3389`.
5. Log in as `ubuntu` with password `1234`.

**SSH access (alternative to RDP):**
```bash
ssh ubuntu@<ec2-public-ip>
# Password: 1234
```

---

## 4. System Setup & SUMO Install Scripts

All automation lives under `cloud-init/` and `scripts/`.

| File | Purpose |
|------|---------|
| `cloud-init/user-data.txt` | First-boot EC2 provisioning (SUMO, TraCI, Python, xRDP) |
| `cloud-init/SETUP.md` | Step-by-step EC2 launch + RDP instructions |
| `scripts/download_base_network.py` | Downloads verified grid4x4 SUMO network (net/rou/sumocfg/tll/nod/edg/con) from LibSignal |
| `scripts/indianize_network.py` | Remodels SUMO network for Indian road conditions (lane changes, G/y/r signals, no buses, Indian vTypes) |
| `scripts/verify_indian_net.py` | Structural validation of Indian network files (no buses, lane changes enabled, signal states valid) |
| `scripts/build_indian_pipeline.sh` | End-to-end pipeline: download base → remodel for India → verify |
| `scripts/traci_smoke_test.py` | Minimal SUMO + TraCI smoke test |

**Build the Indian SUMO network (run inside the EC2 RDP session):**

```bash
cd /home/ubuntu/kartikeya
bash scripts/build_indian_pipeline.sh
```

This produces:
- `sumo/india_network/india_network.net.xml` — road network (one directional edges)
- `sumo/india_network/india_network.rou.xml` — vehicle routes (no buses; car/two-wheeler/auto-rickshaw)
- `sumo/india_network/india_network.tll.xml` — traffic light logic (G/y/r states only)
- `sumo/india_network/india_network.sumocfg` — SUMO simulation configuration
- `sumo/india_network/india_vtypes.add.xml` — Indian vehicle type definitions

**What the pipeline does:**
1. Downloads a complete, verified grid4x4 urban network from LibSignal (real routes, not random trips)
2. Remodels for Indian road conditions: lane-change freedom, edge-level G/y/r signals, no emergency lanes, slip/channelized turn lanes, bus removal, Indian lane widths (3.5m) and urban speeds
3. Verifies all files are structurally valid and functional

**Validate:**

```bash
python scripts/verify_indian_net.py \
  --net sumo/india_network/india_network.net.xml \
  --rou sumo/india_network/india_network.rou.xml \
  --tll sumo/india_network/india_network.tll.xml \
  --cfg sumo/india_network/india_network.sumocfg
```

Or validate with SUMO directly (requires SUMO installed):

```bash
sumo -n sumo/india_network/india_network.net.xml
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
export SUMO_CONFIG=sumo/india_network/india_network.sumocfg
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
- All 11 GitHub tickets are closed with the `ready-for-agent` label.
- Working tree is clean (only untracked `__pycache__` directories, which are not committed).

---

## 7. Troubleshooting

| Symptom | Fix |
|---------|-----|
| RDP black/blank screen | `sudo systemctl restart xrdp` inside the EC2 session |
| `traci` import fails | Activate venv: `source /home/ubuntu/traffic-venv/bin/activate` |
| `SUMO_HOME` missing | `export SUMO_HOME=/usr/share/sumo` |
| RDP port not reachable | Check security group inbound rule for port 3389 |
| SUMO config not found | Run `bash scripts/build_indian_pipeline.sh` first to generate `sumo/india_network/` files |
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
├── scripts/
│   ├── download_base_network.py    # Download verified grid4x4 SUMO network
│   ├── indianize_network.py        # Remodel for Indian road conditions
│   ├── verify_indian_net.py        # Validate Indian network files
│   ├── build_indian_pipeline.sh    # End-to-end pipeline
│   ├── traci_smoke_test.py         # SUMO + TraCI smoke test
│   └── ...
├── sumo/
│   ├── base_network/               # Downloaded base grid4x4 network
│   └── india_network/              # Remodeled Indian network (generated)
│       ├── india_network.net.xml
│       ├── india_network.rou.xml
│       ├── india_network.tll.xml
│       ├── india_network.sumocfg
│       └── india_vtypes.add.xml
└── tests/                          # unit tests (8 test modules)
```
