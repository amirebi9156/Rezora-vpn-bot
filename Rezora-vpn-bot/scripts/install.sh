#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v docker >/dev/null; then echo "❌ Docker not found"; exit 1; fi
if ! docker compose version >/dev/null 2>&1; then echo "❌ docker compose v2 not found"; exit 1; fi

[ -f .env ] || cp .env.example .env

echo "=== Rezora VPN Bot installer ==="
read -rp "Enter BOT_TOKEN (required): " BOT_TOKEN
read -rp "Enter ADMIN_IDS (comma-separated): " ADMIN_IDS
read -rp "Enter BASE_URL (https://bot.example.com) or leave blank for polling: " BASE_URL

# Generate FERNET_KEY if empty
FERNET_KEY_CUR=$(grep -E '^FERNET_KEY=' .env | cut -d= -f2-)
if [ -z "$FERNET_KEY_CUR" ]; then
  FERNET_KEY_CUR=$(python3 - <<'PY'
from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())
PY
)
  echo "Generated FERNET_KEY."
fi

# Generate WEBHOOK_SECRET if empty
WEBHOOK_SECRET_CUR=$(grep -E '^WEBHOOK_SECRET=' .env | cut -d= -f2-)
if [ -z "$WEBHOOK_SECRET_CUR" ]; then
  WEBHOOK_SECRET_CUR=$(python3 - <<'PY'
import secrets,string; print(''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(72)))
PY
)
  echo "Generated WEBHOOK_SECRET."
fi

awk -v BOT_TOKEN="$BOT_TOKEN" \
    -v ADMIN_IDS="$ADMIN_IDS" \
    -v BASE_URL="$BASE_URL" \
    -v FERNET_KEY="$FERNET_KEY_CUR" \
    -v WEBHOOK_SECRET="$WEBHOOK_SECRET_CUR" \
'BEGIN{FS=OFS="="}
 /^BOT_TOKEN=/{print "BOT_TOKEN",BOT_TOKEN;next}
 /^ADMIN_IDS=/{print "ADMIN_IDS",ADMIN_IDS;next}
 /^BASE_URL=/{print "BASE_URL",BASE_URL;next}
 /^FERNET_KEY=/{print "FERNET_KEY",FERNET_KEY;next}
 /^WEBHOOK_SECRET=/{print "WEBHOOK_SECRET",WEBHOOK_SECRET;next}
 {print}' .env > .env.tmp && mv .env.tmp .env

echo "✅ .env ready. Starting..."
docker compose up -d --build
sleep 3
if [ -n "$BASE_URL" ]; then
  echo "Webhook info:"; curl -sS "$BASE_URL/webhook/info" || true
else
  echo "Polling mode enabled."
fi
echo "✅ Done. Send /start to your bot."
