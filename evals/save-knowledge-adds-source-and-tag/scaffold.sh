#!/usr/bin/env bash
# A notebook with an existing jq note: the fact must go there, with a source and a trust tag.
set -euo pipefail
mkdir -p notes/Snippets notes/Inbox "$HOME/.config/ai-knowledge"
cat > notes/Snippets/jq.md <<'MD'
---
title: "jq"
tags: [snippets, json]
---
# jq

## Filters
- `jq '.items[] | .name'` lists the names. verified 2026-10-01.
MD
printf '{"knowledge_dirs": ["%s/notes"], "default_notes_dir": "%s/notes/Inbox", "notes_language": "English"}\n' "$PWD" "$PWD" > "$HOME/.config/ai-knowledge/config.json"
