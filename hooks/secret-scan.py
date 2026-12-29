#!/usr/bin/env python3
"""PostToolUse: warn when a secret appears in a tool call or its output; log it masked (last 4 chars) for rotation."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from common import is_placeholder, load_config, log_exposure  # noqa: E402

PATTERNS = {
    "GitHub token": r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})",
    "GitLab token": r"\bgl(pat|oas|dt|rt|cbt|ptt|ft|imt|soat)-[A-Za-z0-9_.\-]{20,}",
    "AWS access key": r"\b(AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google API key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "Anthropic/OpenAI key": r"\bsk-(ant-)?[A-Za-z0-9_\-]{32,}",
    "Slack token": r"\bxox[abposr]-[A-Za-z0-9-]{10,}",
    "Vault token": r"\bhv[sbr]\.[A-Za-z0-9_\-]{24,}",
    "JWT": r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    "Private key": r"-----BEGIN (RSA |EC |OPENSSH |ENCRYPTED |DSA )?PRIVATE KEY-----",
    # The value is group "v"; example values (YOUR_API_KEY, changeme, <token>...) are ignored.
    "Secret assignment": r"(?i)\b(password|passwd|secret|client_secret|api_key|apikey|access_token|token)\b[\"']?\s*[=:]\s*[\"']?(?P<v>(?![$<{%])[^\s\"',;]{16,})",
}


# Code that handles a secret, not the secret: a call or index (`secrets.token_urlsafe(`), an attribute
# (`settings.db.password`) or a regex group. Without digits, and only when it is not quoted.
CODE = re.compile(r"[A-Za-z_]+(\.[A-Za-z_]+)*[(\[]|[A-Za-z_]+(\.[A-Za-z_]+)+[)\]}:`]*$|\(\[")
# The name of a variable (`GOOGLE_CLIENT_SECRET`), quoted or not.
NAME = re.compile(r"[A-Z]+(_[A-Z]+)+$")


def is_code(value, quoted):
    return bool(NAME.match(value) or (not quoted and CODE.match(value)))


def text_of(value, key=""):
    """Every string of the event, one per line and unescaped; `key: value` for the fields of an object."""
    if isinstance(value, dict):
        return "\n".join(text_of(v, k) for k, v in value.items())
    if isinstance(value, list):
        return "\n".join(text_of(v, key) for v in value)
    return f'{key}: "{value}"' if key else str(value)


def find(text):
    hits = {}
    for kind, rx in PATTERNS.items():
        for m in re.finditer(rx, text):
            if "v" in m.groupdict():
                value, quoted = m.group("v"), text[m.start("v") - 1] in "\"'"
                if is_placeholder(value) or is_code(value, quoted):
                    continue
            hits[f"{kind} (...{m.group(0)[-4:]})"] = kind
    return list(hits)


def main():
    if not load_config()["secret_scan"]:
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    hits = find("\n".join(text_of(v) for v in (event.get("tool_input"), event.get("tool_response")) if v))
    if not hits:
        return
    tool = event.get("tool_name", "?")
    log_exposure(tool, hits)
    msg = f"SECRET EXPOSED in {tool}: {', '.join(hits)}. Rotate it. Logged masked in ~/.local/state/ai-knowledge/exposed-secrets.log"
    msg += " Next time, ask for values like this with the pedir_secreto tool (a desktop window; the value never enters the chat)."
    print(json.dumps({
        "systemMessage": msg,
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": msg + " Say so once, in the first line of your reply (type and where, never the value).",
        },
    }))


if __name__ == "__main__":
    main()
