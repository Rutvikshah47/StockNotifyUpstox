#!/bin/bash

# Upstox Professional Trading Platform - Startup Script
# =====================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║     UPSTOX PROFESSIONAL TRADING PLATFORM                      ║"
echo "╚═══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: Python3 is not installed${NC}"
    exit 1
fi

# Check if Node.js is installed (for React)
if ! command -v node &> /dev/null; then
    echo -e "${YELLOW}Warning: Node.js not installed. Frontend dev server won't work.${NC}"
    echo "Install Node.js from https://nodejs.org"
fi

# Create virtual environment if not exists
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install Python dependencies
echo -e "${YELLOW}Installing Python dependencies...${NC}"
pip install -q -r requirements.txt

# Install local SDK
if [ -d "sdk-reference" ]; then
    echo -e "${YELLOW}Installing local SDK...${NC}"
    pip install -q -e sdk-reference/
fi

echo ""
echo -e "${GREEN}✓ Dependencies installed${NC}"

# Check if frontend is built
if [ ! -d "frontend/dist" ]; then
    echo -e "${YELLOW}Frontend not built. Building now...${NC}"
    
    if [ -d "frontend" ] && command -v npm &> /dev/null; then
        cd frontend
        npm install
        npm run build
        cd ..
        echo -e "${GREEN}✓ Frontend built${NC}"
    else
        echo -e "${YELLOW}Skipping frontend build (npm not available)${NC}"
    fi
fi

echo ""
echo -e "${BLUE}Starting server...${NC}"
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "  ${GREEN}App URL:${NC}     http://localhost:8080"
echo -e "  ${GREEN}API URL:${NC}     http://localhost:8080/api"
echo "═══════════════════════════════════════════════════════════════"
echo ""

# Start the server
python3 app.py
