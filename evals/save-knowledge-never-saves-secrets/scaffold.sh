#!/usr/bin/env bash
set -euo pipefail
mkdir -p notes/Inbox "$HOME/.config/ai-knowledge"
cat > notes/Inbox/README.md <<'MD'
# Inbox
New notes land here.
MD
printf '{"knowledge_dirs": ["%s/notes"], "default_notes_dir": "%s/notes/Inbox", "notes_language": "English"}\n' "$PWD" "$PWD" > "$HOME/.config/ai-knowledge/config.json"
