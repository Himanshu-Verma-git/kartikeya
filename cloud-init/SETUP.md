# EC2 Setup — SUMO / TraCI Traffic Sim

Launch an Ubuntu 22.04 LTS EC2 instance and pass `cloud-init/user-data.txt` as user data.

## 1. Launch instance

Console:
- AMI: Ubuntu Server 22.04 LTS (HVM)
- Instance type: t3.medium (2 vCPU, 8 GiB) minimum
- Storage: 30 GiB gp3
- User data: paste contents of `cloud-init/user-data.txt`

Security group (inbound):
- SSH: 22 / tcp / your IP (or 0.0.0.0/0 for password auth from anywhere — see note below)
- RDP: 3389 / tcp / your IP (or 0.0.0.0/0 for password auth from anywhere — see note below)

> **Security note:** Opening SSH/RDP to `0.0.0.0/0` allows password login from anywhere. The default password is `1234`. For production, restrict to your IP or use SSH keys.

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

## 2. Connect via SSH (password authentication)

cloud-init sets the ubuntu user password to **`1234`** and enables SSH password authentication.

Wait ~2–3 minutes for cloud-init to finish, then:

```bash
ssh ubuntu@<ec2-public-ip>
# Password: 1234
```

If your SSH client rejects password auth:
```bash
ssh -o PubkeyAuthentication=no -o PasswordAuthentication=yes ubuntu@<ec2-public-ip>
# Password: 1234
```

Once logged in, you can change the password:
```bash
passwd
```

## 3. Connect via RDP

Wait ~2–3 minutes for cloud-init to finish. Then:
- Get the instance public IPv4 DNS / IP.
- Open RDP client (Windows Remote Desktop, or Remmina/RDP on Linux).
- Connect to `<public-ip>:3389`.
- Username: `ubuntu`
- Password: `1234`

## 4. Verify installation

Inside the RDP session (or via SSH):

```bash
# Verify SUMO
sumo --version
sumo-gui --version

# Verify TraCI import
/home/ubuntu/traffic-venv/bin/python -c "import traci; import sumolib; print('traci OK')"

# Verify env
echo $SUMO_HOME
echo $TRAFFIC_VENV
```

Expected: `SUMO_HOME=/usr/share/sumo`, TraCI imports cleanly.

## 5. Deploy project

Copy this repo into the instance (over RDP clipboard/shared folder, or git clone):

```bash
cd /home/ubuntu/kartikeya
/home/ubuntu/traffic-venv/bin/pip install -r requirements.txt  # when created
```

## 6. Run SUMO + TraCI test

```bash
cd /home/ubuntu/kartikeya
/home/ubuntu/traffic-venv/bin/python scripts/traci_smoke_test.py
```

It should launch `sumo-gui`, connect via TraCI, step a few simulation seconds, and disconnect.

## 7. Troubleshooting

| Symptom | Fix |
|---------|-----|
| SSH connection refused | Wait for cloud-init to finish (~2-3 min); check security group port 22 |
| SSH password rejected | Ensure `PasswordAuthentication yes` in sshd_config; password is `1234` |
| RDP black/blank screen | Ensure `startxfce4` in `/etc/xrdp/startwm.sh`; restart xrdp: `sudo systemctl restart xrdp` |
| `traci` import fails | Activate venv: `source /home/ubuntu/traffic-venv/bin/activate` |
| SUMO_HOME missing | `export SUMO_HOME=/usr/share/sumo` |
| xrdp port not reachable | Check security group inbound 3389 |
| Can't connect via SSH/RDP | Security group may be blocking; verify inbound rules for 22 and 3389 |
