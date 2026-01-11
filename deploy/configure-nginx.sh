#!/bin/bash
# =============================================================================
# StockNotify - Nginx Configuration Script
# =============================================================================
# Usage: sudo ./deploy/configure-nginx.sh YOUR_DOMAIN_OR_IP
# Example: sudo ./deploy/configure-nginx.sh stocknotify.example.com
# Example: sudo ./deploy/configure-nginx.sh 123.45.67.89
# =============================================================================

if [ -z "$1" ]; then
    echo "Usage: $0 <domain_or_ip>"
    echo "Example: $0 stocknotify.example.com"
    echo "Example: $0 123.45.67.89"
    exit 1
fi

DOMAIN=$1

echo "🌐 Configuring Nginx for: $DOMAIN"

# Create Nginx config
cat > /etc/nginx/sites-available/stocknotify << EOF
# StockNotify - Nginx Configuration
# Domain/IP: $DOMAIN

server {
    listen 80;
    server_name $DOMAIN;

    # Main app (React frontend + API)
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 86400;
    }

    # OAuth callback (must be on specific port for Upstox)
    # Note: You'll need to update Upstox redirect URI to http://$DOMAIN/callback
    location /callback {
        proxy_pass http://127.0.0.1:5000/callback;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }

    # WebSocket support
    location /socket.io/ {
        proxy_pass http://127.0.0.1:8080/socket.io/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_read_timeout 86400;
    }
}
EOF

# Enable site
ln -sf /etc/nginx/sites-available/stocknotify /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test and reload nginx
nginx -t && systemctl reload nginx

echo ""
echo "✅ Nginx configured!"
echo ""
echo "⚠️  IMPORTANT: Update your Upstox Developer App:"
echo "   Redirect URI: http://$DOMAIN/callback"
echo ""
echo "   Then update config.py:"
echo "   REDIRECT_URI = \"http://$DOMAIN/callback\""
echo ""
