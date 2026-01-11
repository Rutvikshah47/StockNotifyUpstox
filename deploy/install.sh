#!/bin/bash
# =============================================================================
# StockNotify - Application Installation Script
# =============================================================================
# Run this after copying files to /opt/stocknotify/
# Usage: cd /opt/stocknotify && ./deploy/install.sh
# =============================================================================

set -e

APP_DIR="/opt/stocknotify"
cd $APP_DIR

echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║           StockNotify - Installation Script                   ║"
echo "╚═══════════════════════════════════════════════════════════════╝"

# Create Python virtual environment
echo "🐍 Creating Python virtual environment..."
python3.11 -m venv venv
source venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Install local SDK
echo "📚 Installing local Upstox SDK..."
pip install -e sdk-reference/

# Build frontend if not already built
if [ ! -d "frontend/dist" ]; then
    echo "🌐 Building frontend..."
    cd frontend
    npm install
    npm run build
    cd ..
fi

# Create logs directory
mkdir -p logs

# Set permissions
chmod +x deploy/*.sh

echo ""
echo "✅ Installation complete!"
echo ""
echo "Next steps:"
echo "  1. Update config.py with your API credentials"
echo "  2. Update REDIRECT_URI to your VM's public URL"
echo "  3. Run: sudo ./deploy/configure-nginx.sh YOUR_DOMAIN_OR_IP"
echo "  4. Run: sudo ./deploy/configure-supervisor.sh"
echo ""
