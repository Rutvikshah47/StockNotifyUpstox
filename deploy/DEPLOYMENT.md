# StockNotify - Remote VM Deployment Guide

## Prerequisites

- Ubuntu 20.04/22.04 VM (AWS EC2, DigitalOcean, GCP, Azure, etc.)
- At least 2GB RAM, 10GB storage
- SSH access to the VM
- Domain name (optional, but recommended)

## Quick Start

### Step 1: Connect to Your VM

```bash
ssh user@your-vm-ip
```

### Step 2: Clone/Upload Application

**Option A: Using Git**
```bash
cd /opt
sudo git clone https://github.com/YOUR_USERNAME/StockNotify.git stocknotify
sudo chown -R $USER:$USER /opt/stocknotify
```

**Option B: Using SCP (from your local machine)**
```bash
# On your local machine
cd /Users/rutvik.shah/Documents/IIFL/upstox-trading
scp -r . user@your-vm-ip:/opt/stocknotify/
```

### Step 3: Run Setup Script

```bash
cd /opt/stocknotify
chmod +x deploy/*.sh
./deploy/setup.sh
```

### Step 4: Install Application

```bash
cd /opt/stocknotify
./deploy/install.sh
```

### Step 5: Configure for Production

1. **Update config.py:**
```bash
nano /opt/stocknotify/config.py
```

Update these values:
```python
API_KEY = "your-actual-api-key"
API_SECRET = "your-actual-api-secret"
REDIRECT_URI = "http://YOUR_VM_IP_OR_DOMAIN/callback"
TELEGRAM_BOT_TOKEN = "your-telegram-bot-token"
TELEGRAM_CHAT_IDS = ["your-chat-id"]
```

2. **Update Upstox Developer Console:**
   - Go to: https://account.upstox.com/developer/apps
   - Edit your app
   - Change Redirect URI to: `http://YOUR_VM_IP_OR_DOMAIN/callback`
   - Save

### Step 6: Configure Nginx & Supervisor

```bash
# Configure Nginx (replace with your domain/IP)
sudo ./deploy/configure-nginx.sh your-domain.com
# OR
sudo ./deploy/configure-nginx.sh 123.45.67.89

# Configure Supervisor
sudo ./deploy/configure-supervisor.sh
```

### Step 7: Open Firewall Ports

```bash
# Ubuntu UFW
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable

# AWS Security Group: Allow inbound TCP 80, 443
```

### Step 8: Start the Application

```bash
sudo supervisorctl start stocknotify
```

### Step 9: Access Your App

Open in browser: `http://YOUR_VM_IP_OR_DOMAIN`

---

## Useful Commands

```bash
# View app status
sudo supervisorctl status stocknotify

# View logs
tail -f /opt/stocknotify/logs/app.log
tail -f /opt/stocknotify/logs/error.log

# Restart app
sudo supervisorctl restart stocknotify

# Restart nginx
sudo systemctl restart nginx
```

---

## Enable HTTPS (Optional but Recommended)

### Using Let's Encrypt (Free SSL)

```bash
# Install certbot
sudo apt install certbot python3-certbot-nginx

# Get SSL certificate (replace domain)
sudo certbot --nginx -d your-domain.com

# Auto-renewal is configured automatically
```

After SSL setup, update:
1. `config.py`: Change `REDIRECT_URI` to use `https://`
2. Upstox Developer Console: Update redirect URI to `https://`

---

## Troubleshooting

### App won't start
```bash
# Check logs
tail -100 /opt/stocknotify/logs/error.log

# Test manually
cd /opt/stocknotify
source venv/bin/activate
python app.py
```

### OAuth callback fails
- Verify REDIRECT_URI matches exactly in config.py AND Upstox console
- Check if ports 5000 and 8080 are accessible locally
- Check nginx config: `sudo nginx -t`

### Telegram not working
- Verify bot token is correct
- Make sure you've started a chat with the bot
- Check chat_id is correct (use /getUpdates API)

### Can't connect to VM
- Check firewall rules (UFW, Security Groups)
- Verify nginx is running: `sudo systemctl status nginx`
- Check app is running: `sudo supervisorctl status stocknotify`

---

## Architecture

```
Internet
    │
    ▼
┌─────────┐     ┌──────────────────────────────────┐
│  Nginx  │────▶│  Port 80/443                     │
│(Reverse │     │  - / → Flask App (8080)          │
│ Proxy)  │     │  - /callback → Auth Server (5000)│
└─────────┘     │  - /socket.io → WebSocket        │
                └──────────────────────────────────┘
                              │
                ┌─────────────┴─────────────┐
                │                           │
                ▼                           ▼
        ┌───────────────┐          ┌───────────────┐
        │ Flask App     │          │ Auth Server   │
        │ Port 8080     │          │ Port 5000     │
        │               │          │               │
        │ - React UI    │          │ - OAuth       │
        │ - REST API    │          │   Callback    │
        │ - WebSocket   │          │               │
        └───────────────┘          └───────────────┘
```

---

## Security Recommendations

1. **Enable HTTPS** - Use Let's Encrypt
2. **Keep READ_ONLY_MODE = True** until you're ready for live trading
3. **Don't commit config.py** with real credentials to git
4. **Use environment variables** for sensitive data in production
5. **Regular updates**: `sudo apt update && sudo apt upgrade`
6. **Firewall**: Only open necessary ports (80, 443)
