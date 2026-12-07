#!/usr/bin/env python3
"""UserPromptSubmit: warn when a chat message seems to contain a password, even a short one.

Only warns and logs. It does not block the message and never stores the value: the log and the
security note keep the type and the length, not the characters.

A value only counts when it looks like a password: it has a digit or a symbol, or it comes right
after "password:" / "password=". "la clave es entender..." or "the password is required" do not.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from common import is_placeholder, load_config, log_exposure  # noqa: E402

PASSWORD = re.compile(
    r"(?i)\b(contrase(?:ñ|n)a|password|passwd|pwd|clave)\b[^\n]{0,40}?(?:(?P<verb>\b(?:es|is)\s+)|(?P<sep>[:=])\s*)[\"']?(?P<v>[^\s\"',;]{3,})")
LOOKS_SECRET = re.compile(r"[\d\W_]")


def find(prompt):
    hits = []
    for m in PASSWORD.finditer(prompt):
        value = m.group("v")
        if is_placeholder(value):
            continue
        # After "es"/"is", a plain word is prose; after ":" or "=", any value counts.
        if m.group("verb") and not LOOKS_SECRET.search(value):
            continue
        hits.append(f"password ({len(value)} characters)")
    return hits


def main():
    if not load_config()["prompt_secret"]:
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    hits = find(event.get("prompt") or "")
    if not hits:
        return
    log_exposure("chat", hits)
    msg = ("POSSIBLE PASSWORD in chat message: " + ", ".join(hits) +
           ". It was sent to the model. Rotate it if it is real. Logged without the value."
           " Next time, ask for values like this with the pedir_secreto tool (a desktop window; the value never enters the chat).")
    print(json.dumps({
        "systemMessage": msg,
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": msg + " Say so once, in the first line of your reply (type only, never the value).",
        },
    }))


if __name__ == "__main__":
    main()
