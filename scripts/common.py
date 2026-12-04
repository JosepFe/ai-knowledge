"""Shared helpers: config, state and Claude Code paths, and the exposed-secret log for ai-knowledge."""
import datetime as dt
import json
import os
import re
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("AI_KNOWLEDGE_CONFIG", HOME / ".config" / "ai-knowledge" / "config.json"))
STATE = Path(os.environ.get("AI_KNOWLEDGE_STATE", HOME / ".local" / "state" / "ai-knowledge"))
# The Claude Code profile in use (CLAUDE_CONFIG_DIR when set), and every profile on this machine.
CLAUDE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
CLAUDE_JSON = CLAUDE_DIR / ".claude.json" if os.environ.get("CLAUDE_CONFIG_DIR") else HOME / ".claude.json"
CLAUDE_DIRS = list(dict.fromkeys(p for p in (CLAUDE_DIR, HOME / ".claude") if p.is_dir())) or [CLAUDE_DIR]

DEFAULTS = {
    "knowledge_dirs": [],      # folders with markdown notes (the "notebook")
    "exclude": [".obsidian", ".git", "node_modules", ".trash"],
    "save_with": "",           # optional skill that knows the user's note format (e.g. "my-notes")
    "default_notes_dir": "",   # where new notes go when nothing fits
    "extra_rules": [],         # personal rules added to the session rules
    "weak_score": 4.0,         # top BM25 score below this counts as a weak search (upper bound)
    "weak_ratio": 0.3,         # ...or below this share of the best score the query could reach (small collections)
    "security_note": "",       # note where the secret hooks log exposed secrets (empty = off)
    "min_coverage": 0.5,       # with 2+ keywords, a top-5 result must hold this share of them (else weak)
    "max_note_kb": 16,         # notes above this size are flagged by --stats
    "notes_language": "",      # language new notes are written in (e.g. "English", "Spanish")
    "note_conventions": "",    # how notes look when there is no save_with skill (frontmatter, links, headings)
    "session_rules": True,     # SessionStart hook adds the curation rules
    "model_routing": True,     # SessionStart hook says when to delegate to explorer, implementer, verifier
    "secret_scan": True,       # PostToolUse hook warns about secrets in tool calls and output
    "prompt_secret": True,     # UserPromptSubmit hook warns about a password typed in the chat
    "mcp_updates": True,       # SessionStart hook checks pinned MCP servers for new releases (network, once a day)
    "guard": False,            # PreToolUse hook: deny infra changes and secret reads, ask before state changes
    "guard_require_aws_profile": False,  # guard: deny AWS CLI calls without --profile
}


def load_config():
    cfg = dict(DEFAULTS)
    if CONFIG.exists():
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    cfg["knowledge_dirs"] = [str(Path(os.path.expanduser(d))) for d in cfg["knowledge_dirs"]]
    return cfg


def state_file(name):
    STATE.mkdir(parents=True, exist_ok=True)
    return STATE / name


def transcripts():
    """Session transcripts of every Claude Code profile on this machine, without duplicates."""
    seen = {}
    for d in CLAUDE_DIRS:
        for p in d.glob("projects/*/*.jsonl"):
            seen.setdefault(p.resolve(), p)
    return [str(p) for p in seen.values()]


# Example values that look like secrets but are not: never warn about them.
PLACEHOLDER = re.compile(
    r"(?i)^(x{3,}|\*{3,}|\.{3,}|<[^>]*>|\$\{?\w+\}?|%\w+%|(your|my|the)[_-]?\w*|changeme|change[_-]me|replace[_-]?me|example\w*|"
    r"dummy\w*|placeholder|redacted|secret|password|token|api[_-]?key|todo|tbd|fixme|test\w*|fake\w*|sample\w*|none|null|undefined)$")


def is_placeholder(value):
    return bool(PLACEHOLDER.match(value.strip("\"'`")))


NOTE_TEXT = {
    "en": ("Exposed secrets", "Secrets exposed in tool calls or chat messages, with rotation status",
           "Type and last 4 characters only, never the value. Change `to rotate` to `rotated` once done.",
           "| Date | Where | Type | Last 4 | Status |", "to rotate"),
    "es": ("Secretos expuestos", "Registro de secretos expuestos en herramientas o en el chat, con estado de rotación",
           "Solo tipo y últimos 4 caracteres, nunca el valor. Cambia `pendiente de rotar` a `rotado` cuando lo hagas.",
           "| Fecha | Dónde | Tipo | Últimos 4 | Estado |", "pendiente de rotar"),
}


def log_exposure(source, hits):
    """Append exposed secrets to the state log and, if configured, to the security note. Never the value.

    hits: descriptions such as "GitHub token (...abcd)" or "password (8 characters)".
    """
    now = dt.datetime.now()
    with open(state_file("exposed-secrets.log"), "a", encoding="utf-8") as f:
        for h in hits:
            f.write(f"{now.isoformat(timespec='seconds')}\t{source}\t{h}\tROTATE\n")
    cfg = load_config()
    if not cfg.get("security_note"):
        return
    title, desc, intro, header, todo = NOTE_TEXT["es" if cfg["notes_language"].lower().startswith(("es", "spa")) else "en"]
    note = Path(cfg["security_note"]).expanduser()
    if not note.exists():
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(
            f"---\ntitle: \"{title}\"\ndescription: \"{desc}\"\ntags: [security, secrets, log]\n"
            f"timestamp: {now:%Y-%m-%dT%H:%M:%S}\n---\n\n# {title}\n\n{intro}\n\n{header}\n|---|---|---|---|---|\n",
            encoding="utf-8")
    with open(note, "a", encoding="utf-8") as f:
        for h in hits:
            kind, _, tail = h.partition(" (...")
            f.write(f"| {now:%Y-%m-%d %H:%M} | {source} | {kind} | {tail.rstrip(')') if tail else '-'} | {todo} |\n")
