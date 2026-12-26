#!/bin/sh
# Installs Whisper (about 900 MB) in ~/.local/share/voice-buttons. No root needed. Delete that folder to uninstall.
set -e
data="${XDG_DATA_HOME:-$HOME/.local/share}/voice-buttons"
command -v arecord >/dev/null || { echo "arecord is missing: install alsa-utils" >&2; exit 1; }
mkdir -p "$data"
[ -x "$data/venv/bin/python" ] || python3 -m venv "$data/venv"
"$data/venv/bin/pip" install -q "faster-whisper==1.2.1"
"$data/venv/bin/python" -c 'import sys
from faster_whisper import WhisperModel
WhisperModel("small", device="cpu", compute_type="int8", download_root=sys.argv[1])' "$data/models"
echo "Ready: $data"
