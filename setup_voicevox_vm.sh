#!/bin/bash
set -e

echo "=== VOICEVOX Server Setup Script (Docker版) ==="
echo "This script will install Docker and run VOICEVOX in a container"

# Update system
echo "[1/4] Updating system..."
sudo apt-get update
sudo apt-get upgrade -y

# Install Docker
echo "[2/4] Installing Docker..."
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Start Docker service
sudo systemctl enable docker
sudo systemctl start docker

# Pull and run VOICEVOX container
echo "[3/4] Pulling VOICEVOX Docker image..."
sudo docker pull voicevox/voicevox_engine:cpu-ubuntu20.04-latest

# Create systemd service for VOICEVOX container
echo "[4/4] Creating systemd service..."
sudo tee /etc/systemd/system/voicevox.service > /dev/null <<EOF
[Unit]
Description=VOICEVOX Engine (Docker)
After=docker.service
Requires=docker.service

[Service]
Type=simple
Restart=always
RestartSec=10
ExecStartPre=-/usr/bin/docker stop voicevox-engine
ExecStartPre=-/usr/bin/docker rm voicevox-engine
ExecStart=/usr/bin/docker run --rm --name voicevox-engine -p 50021:50021 voicevox/voicevox_engine:cpu-ubuntu20.04-latest
ExecStop=/usr/bin/docker stop voicevox-engine

[Install]
WantedBy=multi-user.target
EOF

# Start VOICEVOX service
sudo systemctl daemon-reload
sudo systemctl enable voicevox
sudo systemctl start voicevox

echo ""
echo "=== Setup Complete! ==="
echo "VOICEVOX is now running on http://0.0.0.0:50021"
echo ""
echo "Check status: sudo systemctl status voicevox"
echo "View logs: sudo journalctl -u voicevox -f"
echo "Docker logs: sudo docker logs -f voicevox-engine"
