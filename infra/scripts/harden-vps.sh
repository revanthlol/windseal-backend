#!/usr/bin/env bash
set -euo pipefail

# Idempotent VPS hardening helper for Ubuntu/Debian 4 vCPU / 8 GB / 30 GB box.
# Run as a non-root sudo user AFTER verifying SSH key login works.

echo "=== 1. Swapfile (2 GB, swappiness=10) ==="
if [[ ! -f /swapfile ]]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi
sudo sysctl -w vm.swappiness=10
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-windseal.conf >/dev/null

echo "=== 2. Docker log rotation caps ==="
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sudo install -d /etc/docker
sudo cp "${SCRIPT_DIR}/../docker/daemon.json" /etc/docker/daemon.json
sudo systemctl restart docker

echo "=== 3. Firewall (SSH, HTTP, HTTPS only) ==="
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

echo "=== 4. Fail2ban & unattended upgrades ==="
sudo apt-get update -qq
sudo apt-get install -y fail2ban unattended-upgrades rclone
sudo systemctl enable --now fail2ban

echo "Hardening complete. Remember to disable SSH password auth & root login in /etc/ssh/sshd_config."
