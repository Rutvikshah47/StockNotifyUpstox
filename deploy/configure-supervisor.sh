#!/bin/bash
# =============================================================================
# StockNotify - Supervisor Configuration Script
# =============================================================================
# Usage: sudo ./deploy/configure-supervisor.sh
# =============================================================================

APP_DIR="/opt/stocknotify"
USER=$(whoami)

echo "⚙️ Configuring Supervisor..."

# Create supervisor config
cat > /etc/supervisor/conf.d/stocknotify.conf << EOF
[program:stocknotify]
directory=$APP_DIR
command=$APP_DIR/venv/bin/python app.py
user=$USER
autostart=true
autorestart=true
stopasgroup=true
killasgroup=true
stderr_logfile=$APP_DIR/logs/error.log
stdout_logfile=$APP_DIR/logs/app.log
environment=PYTHONUNBUFFERED=1
EOF

# Reload supervisor
supervisorctl reread
supervisorctl update

echo ""
echo "✅ Supervisor configured!"
echo ""
echo "Useful commands:"
echo "  Start:   sudo supervisorctl start stocknotify"
echo "  Stop:    sudo supervisorctl stop stocknotify"
echo "  Restart: sudo supervisorctl restart stocknotify"
echo "  Status:  sudo supervisorctl status stocknotify"
echo "  Logs:    tail -f $APP_DIR/logs/app.log"
echo ""
