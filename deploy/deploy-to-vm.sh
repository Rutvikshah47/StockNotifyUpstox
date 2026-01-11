#!/bin/bash
# =============================================================================
# StockNotify - Quick Deploy Script
# =============================================================================
# Run this from your LOCAL machine to deploy to a remote VM
# Usage: ./deploy/deploy-to-vm.sh user@your-vm-ip
# =============================================================================

if [ -z "$1" ]; then
    echo "Usage: $0 user@vm-ip"
    echo "Example: $0 ubuntu@123.45.67.89"
    exit 1
fi

VM=$1
APP_DIR="/opt/stocknotify"

echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║           StockNotify - Deploy to VM                          ║"
echo "╚═══════════════════════════════════════════════════════════════╝"

echo "🚀 Deploying to: $VM"
echo ""

# Create directory on VM
echo "📁 Creating app directory..."
ssh $VM "sudo mkdir -p $APP_DIR && sudo chown \$USER:\$USER $APP_DIR"

# Sync files (excluding unnecessary items)
echo "📤 Uploading files..."
rsync -avz --progress \
    --exclude 'venv/' \
    --exclude 'node_modules/' \
    --exclude '__pycache__/' \
    --exclude '*.pyc' \
    --exclude '.git/' \
    --exclude 'logs/' \
    --exclude 'trading.db' \
    --exclude 'access_token.json' \
    --exclude '.env' \
    ./ $VM:$APP_DIR/

# Run setup on VM
echo "⚙️ Running setup..."
ssh $VM "cd $APP_DIR && chmod +x deploy/*.sh"

echo ""
echo "✅ Files uploaded!"
echo ""
echo "Now SSH to your VM and run:"
echo "  ssh $VM"
echo "  cd $APP_DIR"
echo "  ./deploy/setup.sh       # First time only"
echo "  ./deploy/install.sh     # Install dependencies"
echo "  # Update config.py with your credentials"
echo "  sudo ./deploy/configure-nginx.sh YOUR_DOMAIN_OR_IP"
echo "  sudo ./deploy/configure-supervisor.sh"
echo ""
