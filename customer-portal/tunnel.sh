#!/bin/bash
# Cloudflare Tunnel - 启动外网访问
# 前置条件: brew install cloudflared proxychains-ng
# 需要 proxy 在 127.0.0.1:7890 运行

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# 确保后端在运行
if ! curl -s http://localhost:8000/api/config > /dev/null 2>&1; then
    echo "启动后端服务..."
    ../.venv/bin/python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
    sleep 3
fi

# 生成 proxychains 配置
cat > /tmp/proxychains-tunnel.conf << 'EOF'
localnet 127.0.0.0/8
localnet 10.0.0.0/8
localnet 172.16.0.0/12
localnet 192.168.0.0/16
localnet ::1/128

[ProxyList]
http 127.0.0.1 7890
EOF

echo "启动 Cloudflare Tunnel..."
proxychains4 -f /tmp/proxychains-tunnel.conf cloudflared tunnel --url http://127.0.0.1:8000
