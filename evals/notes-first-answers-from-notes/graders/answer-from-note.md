---
type: llm
---
The reply answers with `depends_on` and `condition: service_healthy` together with a `healthcheck` on the database service (for example `pg_isready`), and it cites the user's note (`podman-compose.md`, ideally with a line number) as the source. It does not present anything beyond the note as verified.
