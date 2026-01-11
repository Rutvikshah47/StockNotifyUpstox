#!/bin/bash
# =============================================================================
# StockNotify - Remote VM Setup Script
# =============================================================================
# Run this script on your remote VM to set up the application
# Usage: chmod +x setup.sh && ./setup.sh
# =============================================================================

set -e

echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║           StockNotify - VM Setup Script                       ║"
echo "╚═══════════════════════════════════════════════════════════════╝"

# Update system
echo "📦 Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
echo "🐍 Installing Python 3.11..."
sudo apt install -y python3.11 python3.11-venv python3.11-dev python3-pip

# Install Node.js (for frontend build if needed)
echo "📗 Installing Node.js..."
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs

# Install nginx for reverse proxy
echo "🌐 Installing Nginx..."
sudo apt install -y nginx

# Install supervisor for process management
echo "⚙️ Installing Supervisor..."
sudo apt install -y supervisor

# Install git
echo "📂 Installing Git..."
sudo apt install -y git

# Create app directory
echo "📁 Creating application directory..."
sudo mkdir -p /opt/stocknotify
sudo chown $USER:$USER /opt/stocknotify

echo ""
echo "✅ System setup complete!"
echo ""
echo "Next steps:"
echo "  1. Copy your application files to /opt/stocknotify/"
echo "  2. Run: cd /opt/stocknotify && ./deploy/install.sh"
echo ""
