#!/bin/sh
# Runs dictate.py with the Python that setup.sh prepared. Usage: dictate.sh <language>
here=$(cd "$(dirname "$0")" && pwd)
data="${XDG_DATA_HOME:-$HOME/.local/share}/voice-buttons"
if [ ! -x "$data/venv/bin/python" ]; then
  echo "Whisper is not installed. Run: sh $here/setup.sh" >&2
  exit 3
fi
exec "$data/venv/bin/python" "$here/dictate.py" "$data/models" "${1:-es}"
