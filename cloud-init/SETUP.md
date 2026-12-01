# EC2 Setup — SUMO / TraCI Traffic Sim

Launch an Ubuntu 22.04 LTS EC2 instance and pass `cloud-init/user-data.txt` as user data.

## 1. Launch instance

Console:
- AMI: Ubuntu Server 22.04 LTS (HVM)
- Instance type: t3.medium (2 vCPU, 8 GiB) minimum
- Storage: 30 GiB gp3
- User data: paste contents of `cloud-init/user-data.txt`

Security group (inbound):
- SSH: 22 / tcp / your IP
- RDP: 3389 / tcp / your IP

CLI example:
```bash
aws ec2 run-instances \
  --image-id ami-0abcdef1234567890 \
  --instance-type t3.medium \
  --key-name my-key \
  --security-group-ids sg-xxxxx \
  --subnet-id subnet-xxxxx \
  --user-data file://cloud-init/user-data.txt \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=traffic-sim}]'
```

## 2. Connect via RDP

Wait ~2–3 minutes for cloud-init to finish. Then:
- Get the instance public IPv4 DNS / IP.
- Open RDP client (Windows Remote Desktop, or Remmina/RDP on Linux).
- Connect to `<public-ip>:3389`.
- Username: `ubuntu` (no password by default; if prompted, use the instance's default Ubuntu password or set one via `sudo passwd ubuntu` over SSH first).

## 3. Verify installation inside the RDP session

Open a terminal in the XFCE desktop:

```bash
# Verify SUMO
sumo --version
sumo-gui --version

# Verify TraCI import
/home/ubuntu/traffic-venv/bin/python -c "import traci; import sumolib; print('traci OK')"

# Verify env
echo $SUMO_HOME
```

Expected: `SUMO_HOME=/usr/share/sumo`, TraCI imports cleanly.

## 4. Deploy project

Copy this repo into the instance (over RDP clipboard/shared folder, or git clone):

```bash
cd /home/ubuntu/kartikeya
/home/ubuntu/traffic-venv/bin/pip install -r requirements.txt  # when created
```

## 5. Run SUMO + TraCI test

A minimal smoke test (see implementation pieces):

```bash
cd /home/ubuntu/kartikeya
/home/ubuntu/traffic-venv/bin/python scripts/traci_smoke_test.py
```

It should launch `sumo-gui`, connect via TraCI, step a few simulation seconds, and disconnect.

## 6. Troubleshooting

| Symptom | Fix |
|---------|-----|
| RDP black/blank screen | Ensure `startxfce4` in `/etc/xrdp/startwm.sh`; restart xrdp: `sudo systemctl restart xrdp` |
| `traci` import fails | Activate venv: `source /home/ubuntu/traffic-venv/bin/activate` |
| SUMO_HOME missing | `export SUMO_HOME=/usr/share/sumo` |
| xrdp port not reachable | Check security group inbound 3389 |
