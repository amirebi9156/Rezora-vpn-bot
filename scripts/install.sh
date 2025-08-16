#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v docker &>/dev/null; then echo "❌ Docker not found"; exit 1; fi
if ! docker compose version >/dev/null 2>&1; then echo "❌ docker compose v2 not found"; exit 1; fi

[ -f .env ] || cp .env.example .env

echo "=== Rezora VPN Bot installer ==="
read -rp "Enter BOT_TOKEN (required): " BOT_TOKEN
read -rp "Enter ADMIN_IDS (comma-separated, e.g. 123,456): " ADMIN_IDS
read -rp "Enter BASE_URL (e.g. https://bot.example.com) or leave blank for polling: " BASE_URL

# Generate FERNET if empty
FERNET_KEY=$(grep -E '^FERNET_KEY=' .env | cut -d= -f2-)
if [ -z "$FERNET_KEY" ]; then
  FERNET_KEY=$(python3 - <<'PY'
from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())
PY
)
  echo "Generated FERNET_KEY."
fi

# Generate WEBHOOK_SECRET if empty
WEBHOOK_SECRET=$(grep -E '^WEBHOOK_SECRET=' .env | cut -d= -f2-)
if [ -z "$WEBHOOK_SECRET" ]; then
  WEBHOOK_SECRET=$(python3 - <<'PY'
import secrets, string
alphabet = string.ascii_letters + string.digits
print(''.join(secrets.choice(alphabet) for _ in range(72)))
PY
)
  echo "Generated WEBHOOK_SECRET."
fi

# Write .env
awk -v BOT_TOKEN="$BOT_TOKEN"     -v ADMIN_IDS="$ADMIN_IDS"     -v BASE_URL="$BASE_URL"     -v FERNET_KEY="$FERNET_KEY"     -v WEBHOOK_SECRET="$WEBHOOK_SECRET" 'BEGIN{FS=OFS="="}
 /^BOT_TOKEN=/{print "BOT_TOKEN",BOT_TOKEN; next}
 /^ADMIN_IDS=/{print "ADMIN_IDS",ADMIN_IDS; next}
 /^BASE_URL=/{print "BASE_URL",BASE_URL; next}
 /^FERNET_KEY=/{print "FERNET_KEY",FERNET_KEY; next}
 /^WEBHOOK_SECRET=/{print "WEBHOOK_SECRET",WEBHOOK_SECRET; next}
 {print}
' .env > .env.tmp && mv .env.tmp .env

chmod +x scripts/install.sh
echo "✅ .env ready."
echo "Starting services..."
docker compose up -d --build
echo "Waiting 3s..."; sleep 3

if [ -n "$BASE_URL" ]; then
  echo "Webhook info:"
  curl -sS "$BASE_URL/webhook/info" || true
else
  echo "Polling mode enabled (no BASE_URL)."
fi
echo "Done. Open Telegram and send /start to your bot."
