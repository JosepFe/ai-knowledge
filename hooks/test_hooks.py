#!/usr/bin/env python3
"""Cases for the Python hooks and kb.py: python3 hooks/test_hooks.py (no packages). Exit 1 on any failure."""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="ak-test-"))
os.environ["AI_KNOWLEDGE_STATE"] = str(TMP / "state")
os.environ["AI_KNOWLEDGE_CONFIG"] = str(TMP / "config.json")
(TMP / "notes").mkdir()
(TMP / "config.json").write_text('{"knowledge_dirs": ["%s"]}' % (TMP / "notes"), encoding="utf-8")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


prompt = load("prompt_secret", ROOT / "hooks" / "prompt-secret.py")
scan = load("secret_scan", ROOT / "hooks" / "secret-scan.py")

FAKE_GH = "ghp_" + "a1B2" * 9  # built here so the file itself holds no token-shaped string
FAKE_VALUE = "9f8e7d6c" + "5b4a3928" + "1706"
cases = [
    # prompt-secret: prose is not a password.
    ("prose, Spanish", prompt.find("la clave es entender el flujo"), []),
    ("prose, English", prompt.find("the password is required by the form"), []),
    ("placeholder", prompt.find("password: changeme"), []),
    ("after a colon", prompt.find("my password: hunter"), ["password (6 characters)"]),
    ("after 'es', with digits", prompt.find("la contraseña es Gato2024"), ["password (8 characters)"]),
    # secret-scan: real-looking tokens yes, example values no.
    ("GitHub token", [h.split(" (")[0] for h in scan.find(f"token {FAKE_GH}")], ["GitHub token"]),
    ("example assignment", scan.find("API_KEY=YOUR_API_KEY_HERE_PLEASE"), []),
    ("env reference", scan.find("password=${DB_PASSWORD_FROM_VAULT}"), []),
    ("real assignment", [h.split(" (")[0] for h in scan.find("client_secret = " + FAKE_VALUE)], ["Secret assignment"]),
    # secret-scan: code that handles a secret is not a secret.
    ("call", scan.find("token = secrets.token_urlsafe(32)"), []),
    ("call with an argument", scan.find("secret=hash_password(plain_value)"), []),
    ("attribute", scan.find("password=settings.database.password"), []),
    ("regex", scan.find("token=([A-Za-z0-9_-]+)"), []),
    ("name of a variable", scan.find('secret: "GOOGLE_CLIENT_SECRET"'), []),
    # ...but a literal still is, quoted or not, also when it looks a bit like code.
    ("quoted literal", len(scan.find(f'password = "{FAKE_VALUE}"')), 1),
    ("quoted, code-like", len(scan.find('password = "correct.horse.battery"')), 1),
    ("passphrase", len(scan.find("password=correct_horse_battery")), 1),
    ("symbols and digits", len(scan.find("password=Xk9(" + FAKE_VALUE)), 1),
    # secret-scan: the event is read as text, not as escaped JSON.
    ("quoted inside a command", len(scan.find(scan.text_of({"command": f'export X; password="{FAKE_VALUE}"'}))), 1),
    ("field of an object", len(scan.find(scan.text_of({"a": [{"password": FAKE_VALUE}]}))), 1),
    ("code over two lines", scan.find(scan.text_of({"stdout": "token = build_the_token(\n    user)"})), []),
]

# kb.py: a "# comment" inside a code block is not a heading; "#tag" is not a heading either.
(TMP / "notes" / "docker.md").write_text(
    "# Docker\n\n## Clean up\n\n```bash\n# remove dangling images\ndocker image prune\n```\n#tag line\n", encoding="utf-8")
kb = load("kb", ROOT / "scripts" / "kb.py")
heads = [head for _, _, head, _ in kb.chunks()]
cases.append(("kb headings", heads, ["Docker", "Clean up"]))

# session-rules: the routing rule shows without notes configured, and goes away when turned off.
import json
import subprocess


def session_rules(cfg):
    (TMP / "rules.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ, AI_KNOWLEDGE_CONFIG=str(TMP / "rules.json"))
    out = subprocess.run([sys.executable, str(ROOT / "hooks" / "session-rules.py")], env=env, capture_output=True, text=True).stdout
    return [a for a in ("explorer", "implementer", "verifier") if f"ai-knowledge:{a}" in out]


cases.append(("routing on by default", session_rules({}), ["explorer", "implementer", "verifier"]))
cases.append(("routing off", session_rules({"model_routing": False}), []))

failed = [(n, got, want) for n, got, want in cases if got != want]
for n, got, want in failed:
    print(f"FAIL  {n}: got {got}, want {want}")
print(f"{len(cases) - len(failed)}/{len(cases)} passed")
sys.exit(1 if failed else 0)
