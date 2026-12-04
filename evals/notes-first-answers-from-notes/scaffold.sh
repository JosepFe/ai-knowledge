#!/usr/bin/env bash
# A configured notebook in ./notes whose note already answers the question. HOME is the run's temporary home.
set -euo pipefail
mkdir -p notes/DevOps "$HOME/.config/ai-knowledge"
cat > notes/DevOps/podman-compose.md <<'MD'
---
title: "podman-compose"
tags: [devops, podman]
---
# podman-compose

Last reviewed: 2026-11-20

## Wait for a healthy dependency
- `depends_on: { db: { condition: service_healthy } }` plus a `healthcheck` on `db` (`test: ["CMD", "pg_isready", "-U", "app"]`) makes the API start only when Postgres answers. Source: podman-compose 1.2.0 run locally, verified 2026-11-20.
- Without the healthcheck, `condition: service_healthy` waits forever. verified 2026-11-20.

## Rootless ports
- Ports under 1024 need `net.ipv4.ip_unprivileged_port_start`. from podman docs 2026-10-02.
MD
cat > notes/cooking.md <<'MD'
# Cooking
## Bread
- 65% hydration for a first loaf.
MD
printf '{"knowledge_dirs": ["%s/notes"], "notes_language": "English"}\n' "$PWD" > "$HOME/.config/ai-knowledge/config.json"
