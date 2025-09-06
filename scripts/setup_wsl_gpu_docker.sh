#!/usr/bin/env bash
set -euo pipefail

echo "==> This script prepares WSL2 for GPU-enabled Docker (no Docker Desktop)."
echo "    It will: enable systemd, install Docker Engine + compose plugin,"
echo "    install NVIDIA Container Toolkit, and configure the Docker runtime."

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run as root: sudo $0" >&2
  exit 1
fi

echo "==> Enabling systemd in /etc/wsl.conf"
cat >/etc/wsl.conf <<'EOF'
[boot]
systemd=true
EOF

echo "==> Installing Docker Engine and compose plugin"
apt-get update -y
apt-get install -y ca-certificates curl gnupg lsb-release
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg
ARCH=$(dpkg --print-architecture)
CODENAME=$(lsb_release -cs)
echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${CODENAME} stable" > /etc/apt/sources.list.d/docker.list
apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

if ! id -nG "$SUDO_USER" | grep -qw docker; then
  usermod -aG docker "$SUDO_USER"
  echo "==> Added $SUDO_USER to docker group (you must log out/in)."
fi

echo "==> Installing NVIDIA Container Toolkit"
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | gpg --dearmor -o /etc/apt/keyrings/nvidia-container-toolkit.gpg
curl -fsSL https://nvidia.github.io/libnvidia-container/$distribution/libnvidia-container.list | \
  sed 's#deb https://#deb [signed-by=/etc/apt/keyrings/nvidia-container-toolkit.gpg] https://#g' | \
  tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
apt-get update -y
apt-get install -y nvidia-container-toolkit

echo "==> Configuring Docker to use NVIDIA runtime"
nvidia-ctk runtime configure --runtime=docker
systemctl enable docker
systemctl restart docker

echo
echo "Done. IMPORTANT: In Windows, run:  wsl --shutdown  then reopen your distro."
echo "Then test GPU passthrough:"
echo "  docker run --rm --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi"
echo
echo "To start this stack with GPU-enabled Ollama:"
echo "  docker compose up -d ollama ollama-init"
echo "  docker compose up -d backend frontend"

