#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

root=0
if [ "$(id -u)" -eq 0 ]; then
  root=1
fi

if ! command -v python3 >/dev/null 2>&1; then
  if [ "$root" -eq 1 ] && command -v apt-get >/dev/null 2>&1; then
    apt-get update
    apt-get install -y python3 python3-venv python3-pip
  else
    echo "python3 is required but not installed; install it and re-run." >&2
    exit 1
  fi
fi

if ! python3 -m venv --help >/dev/null 2>&1; then
  if [ "$root" -eq 1 ] && command -v apt-get >/dev/null 2>&1; then
    apt-get install -y python3-venv
  else
    echo "python3-venv is required; install it and re-run." >&2
    exit 1
  fi
fi

if [ "$root" -eq 1 ] && command -v apt-get >/dev/null 2>&1; then
  apt-get install -y libfreetype6 libjpeg62-turbo fonts-dejavu-core >/dev/null
fi

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
chmod +x run.sh
chmod +x test.py push.sh

mkdir -p assets/fonts
if [ ! -f assets/fonts/Anton-Regular.ttf ] && command -v curl >/dev/null 2>&1; then
  if ! curl -fsSL --max-time 20 -o assets/fonts/Anton-Regular.ttf \
      https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf; then
    rm -f assets/fonts/Anton-Regular.ttf
    echo "Anton font download failed; captions will use a fallback font." >&2
  fi
fi

if [ ! -f assets/fonts/NotoSans-Regular.ttf ] && command -v curl >/dev/null 2>&1; then
  if ! curl -fsSL --max-time 30 -o assets/fonts/NotoSans-Regular.ttf \
      https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf; then
    rm -f assets/fonts/NotoSans-Regular.ttf
    echo "Noto Sans download failed; quotes may fail on non-Latin text." >&2
  fi
fi

exec ./run.sh
