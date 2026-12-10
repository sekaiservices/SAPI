#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PY=.venv/bin/python
if [ ! -x "$PY" ]; then
  echo "No .venv found. Run ./setup.sh first." >&2
  exit 1
fi

cfg() { "$PY" -c "from core.config import CONFIG; print(getattr(CONFIG, '$1'))"; }

host=$(cfg host)
port=$(cfg port)
workers=$(cfg workers)
max_requests=$(cfg max_requests)
jitter=$(cfg max_requests_jitter)
timeout=$(cfg timeout)
grace=$(cfg graceful_timeout)
keepalive=$(cfg keep_alive)
tunnel_enabled=$(cfg cloudflared_enabled)

exec_args=(
  --workers "$workers"
  --bind "$host:$port"
  --max-requests "$max_requests"
  --max-requests-jitter "$jitter"
  --timeout "$timeout"
  --graceful-timeout "$grace"
  --keep-alive "$keepalive"
  --access-logfile -
  --error-logfile -
  app:app
)

echo "Starting SAPI on $host:$port with $workers worker(s)"
"$PY" -m gunicorn "${exec_args[@]}" &
gunicorn_pid=$!
tunnel_pid=""

if [ "$tunnel_enabled" = "True" ]; then
  if ! command -v cloudflared >/dev/null 2>&1; then
    echo "cloudflared not found on PATH; tunnel not started." >&2
  else
    token=$(cfg cloudflared_token)
    config=$(cfg cloudflared_config)
    if [ "$token" != "None" ]; then
      echo "Starting Cloudflare Tunnel with token"
      cloudflared tunnel run --token "$token" &
      tunnel_pid=$!
    elif [ "$config" != "None" ]; then
      echo "Starting Cloudflare Tunnel with $config"
      cloudflared tunnel --config "$config" run &
      tunnel_pid=$!
    else
      echo "Tunnel enabled but neither a token nor a config.yml was found." >&2
    fi
  fi
fi

cleanup() {
  [ -n "$tunnel_pid" ] && kill "$tunnel_pid" 2>/dev/null || true
  kill "$gunicorn_pid" 2>/dev/null || true
}
trap cleanup INT TERM EXIT
wait "$gunicorn_pid"
