#!/usr/bin/env bash
# EC2 cloud-init verification & remediation script
# Checks each item from cloud-init and installs/configures anything missing.
# Run: bash ec2_verify_and_fix.sh
set -euo pipefail

echo "=============================================="
echo "  EC2 cloud-init verification & remediation"
echo "=============================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ok()   { echo -e "${GREEN}[OK]${NC}   $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
fail() { echo -e "${RED}[FAIL]${NC} $1"; }

# ---------------------------------------------------------------------------
# 0. Detect distro
# ---------------------------------------------------------------------------
if [ -f /etc/os-release ]; then
    . /etc/os-release
    OS=$ID
    VER=$VERSION_ID
else
    OS="unknown"
    VER="unknown"
fi
echo "Detected OS: $OS $VER"
echo ""

if [ "$OS" != "ubuntu" ]; then
    warn "This script is tuned for Ubuntu 22.04. Continuing anyway..."
fi

# ---------------------------------------------------------------------------
# 1. System packages
# ---------------------------------------------------------------------------
echo "--- 1. System packages ---"

REQUIRED_PKGS=(
    python3
    python3-pip
    python3-venv
    python3-tk
    xrdp
    xfce4
    xfce4-goodies
    libgl1-mesa-glx
    libgl1-mesa-dri
    x11-apps
    xvfb
    curl
    wget
    gnupg
    software-properties-common
    sumo
    sumo-tools
    sumo-doc
    traci
)

MISSING_PKGS=()
for pkg in "${REQUIRED_PKGS[@]}"; do
    if dpkg -s "$pkg" >/dev/null 2>&1; then
        ok "Package installed: $pkg"
    else
        warn "Package missing: $pkg"
        MISSING_PKGS+=("$pkg")
    fi
done

if [ ${#MISSING_PKGS[@]} -gt 0 ]; then
    echo "Installing missing packages: ${MISSING_PKGS[*]}"
    apt-get update -y
    apt-get install -y "${MISSING_PKGS[@]}"
    ok "Finished installing missing packages"
else
    ok "All required packages installed"
fi
echo ""

# ---------------------------------------------------------------------------
# 2. SUMO_HOME environment
# ---------------------------------------------------------------------------
echo "--- 2. SUMO_HOME environment ---"

if grep -q 'SUMO_HOME=/usr/share/sumo' /etc/environment 2>/dev/null; then
    ok "SUMO_HOME set in /etc/environment"
else
    warn "SUMO_HOME missing from /etc/environment"
    echo 'SUMO_HOME=/usr/share/sumo' >> /etc/environment
    ok "Added SUMO_HOME to /etc/environment"
fi

export SUMO_HOME=/usr/share/sumo
echo ""

# ---------------------------------------------------------------------------
# 3. Python virtual environment
# ---------------------------------------------------------------------------
echo "--- 3. Python virtual environment ---"

VENV_DIR="/home/ubuntu/traffic-venv"

if [ -d "$VENV_DIR" ]; then
    ok "Venv directory exists: $VENV_DIR"
else
    warn "Venv missing: $VENV_DIR"
    python3 -m venv "$VENV_DIR"
    ok "Created venv at $VENV_DIR"
fi

VENV_PYTHON="$VENV_DIR/bin/python"

if [ -x "$VENV_PYTHON" ]; then
    ok "Venv python executable exists"
else
    fail "Venv python not found at $VENV_PYTHON"
fi

# Ensure ownership
chown -R ubuntu:ubuntu "$VENV_DIR" 2>/dev/null || true
ok "Venv ownership set to ubuntu:ubuntu"
echo ""

# ---------------------------------------------------------------------------
# 4. Python packages in venv
# ---------------------------------------------------------------------------
echo "--- 4. Python packages in venv ---"

REQUIRED_PIP_PKGS=(
    traci
    sumolib
    numpy
    pyyaml
)

for pkg in "${REQUIRED_PIP_PKGS[@]}"; do
    if "$VENV_PYTHON" -c "import $pkg" 2>/dev/null; then
        ok "Python package installed: $pkg"
    else
        warn "Python package missing: $pkg"
        "$VENV_PYTHON" -m pip install --upgrade pip >/dev/null 2>&1 || true
        "$VENV_PYTHON" -m pip install "$pkg"
        ok "Installed Python package: $pkg"
    fi
done
echo ""

# ---------------------------------------------------------------------------
# 5. Project directory
# ---------------------------------------------------------------------------
echo "--- 5. Project directory ---"

PROJECT_DIR="/home/ubuntu/kartikeya"

if [ -d "$PROJECT_DIR" ]; then
    ok "Project directory exists: $PROJECT_DIR"
else
    warn "Project directory missing: $PROJECT_DIR"
    mkdir -p "$PROJECT_DIR"
    ok "Created project directory: $PROJECT_DIR"
fi

chown -R ubuntu:ubuntu "$PROJECT_DIR" 2>/dev/null || true
ok "Project directory ownership set to ubuntu:ubuntu"
echo ""

# ---------------------------------------------------------------------------
# 6. xRDP service
# ---------------------------------------------------------------------------
echo "--- 6. xRDP service ---"

if systemctl is-enabled xrdp >/dev/null 2>&1; then
    ok "xrdp is enabled"
else
    warn "xrdp is not enabled"
    systemctl enable xrdp || true
    ok "Enabled xrdp"
fi

if systemctl is-active xrdp >/dev/null 2>&1; then
    ok "xrdp is running"
else
    warn "xrdp is not running"
    systemctl start xrdp || true
    sleep 2
    if systemctl is-active xrdp >/dev/null 2>&1; then
        ok "Started xrdp"
    else
        fail "Failed to start xrdp (check logs: journalctl -u xrdp)"
    fi
fi
echo ""

# ---------------------------------------------------------------------------
# 7. SSH service & password authentication
# ---------------------------------------------------------------------------
echo "--- 7. SSH service & password auth ---"

if systemctl is-enabled ssh >/dev/null 2>&1; then
    ok "SSH is enabled"
else
    warn "SSH is not enabled"
    systemctl enable ssh || true
    ok "Enabled SSH"
fi

if systemctl is-active ssh >/dev/null 2>&1; then
    ok "SSH is running"
else
    warn "SSH is not running"
    systemctl start ssh || true
    ok "Started SSH"
fi

# Check password authentication in sshd_config
SSHD_CONFIG="/etc/ssh/sshd_config"
if [ -f "$SSHD_CONFIG" ] && grep -q '^[[:space:]]*PasswordAuthentication[[:space:]]\+yes' "$SSHD_CONFIG" 2>/dev/null; then
    ok "SSH password authentication enabled"
else
    warn "SSH password authentication not enabled"
    cat >> "$SSHD_CONFIG" <<'EOF'

# Added by ec2_verify_and_fix.sh
PasswordAuthentication yes
EOF
    systemctl restart ssh || true
    ok "Enabled SSH password authentication and restarted sshd"
fi
echo ""

# ---------------------------------------------------------------------------
# 8. Ubuntu user password
# ---------------------------------------------------------------------------
echo "--- 8. Ubuntu user password ---"

if passwd -S ubuntu 2>/dev/null | grep -q 'P'; then
    ok "Ubuntu user has a password set"
else
    warn "Ubuntu user has no usable password"
    echo "ubuntu:1234" | chpasswd
    ok "Set ubuntu password to 1234"
fi
echo ""

# ---------------------------------------------------------------------------
# 9. SUMO binaries
# ---------------------------------------------------------------------------
echo "--- 9. SUMO binaries ---"

if command -v sumo >/dev/null 2>&1; then
    ok "sumo binary found: $(command -v sumo)"
else
    warn "sumo binary not found in PATH"
fi

if command -v sumo-gui >/dev/null 2>&1; then
    ok "sumo-gui binary found: $(command -v sumo-gui)"
else
    warn "sumo-gui binary not found in PATH"
fi
echo ""

# ---------------------------------------------------------------------------
# 10. TraCI import test
# ---------------------------------------------------------------------------
echo "--- 10. TraCI import test ---"

if "$VENV_PYTHON" -c "import traci; import sumolib; print('traci OK')" 2>/dev/null; then
    ok "TraCI imports successfully in venv"
else
    warn "TraCI import failed in venv"
    "$VENV_PYTHON" -m pip install traci sumolib numpy pyyaml
    ok "Re-installed TraCI dependencies"
fi
echo ""

# ---------------------------------------------------------------------------
# 11. Xvfb availability (for headless GUI)
# ---------------------------------------------------------------------------
echo "--- 11. Xvfb (headless GUI support) ---"

if command -v Xvfb >/dev/null 2>&1; then
    ok "Xvfb found: $(command -v Xvfb)"
else
    warn "Xvfb not found"
    apt-get install -y xvfb
    ok "Installed Xvfb"
fi
echo ""

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo "=============================================="
echo "  Verification & remediation complete"
echo "=============================================="
echo ""
echo "Next steps:"
echo "  1. SSH:  ssh ubuntu@<ec2-public-ip>     (password: 1234)"
echo "  2. RDP:  <ec2-public-ip>:3389           (user: ubuntu, pass: 1234)"
echo "  3. Activate venv: source /home/ubuntu/traffic-venv/bin/activate"
echo "  4. Build SUMO network: cd /home/ubuntu/kartikeya && bash scripts/build_indian_pipeline.sh"
echo "  5. Run smoke test:   python scripts/traci_smoke_test.py"
echo ""