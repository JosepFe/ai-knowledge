#!/usr/bin/env python3
"""Cases for ask_secret.py: python3 scripts/test_ask_secret.py (no packages). Exit 1 on any failure."""
import importlib.util
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "ask_secret.py"
TMP = Path(tempfile.mkdtemp(prefix="ak-ask-test-"))

spec = importlib.util.spec_from_file_location("ask_secret", SCRIPT)
ask = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ask)

failures = []


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


def rejects(dest):
    try:
        ask.parse_dest(dest)
    except ValueError:
        return True
    return False


# upsert_env
check("upsert keeps lines", ask.upsert_env("# c\nA=1\n\nB=2\n", "B", "9"), "# c\nA=1\n\nB=9\n")
check("upsert appends", ask.upsert_env("# c\nA=1\n\n", "B", "9"), "# c\nA=1\n\nB=9\n")
check("upsert no trailing newline", ask.upsert_env("A=1", "B", "9"), "A=1\nB=9\n")
check("upsert replaces all", ask.upsert_env("B=1\nA=2\nB=3\n", "B", "x"), "B=x\nA=2\nB=x\n")
check("upsert new file", ask.upsert_env("", "B", "9"), "B=9\n")
check("upsert prefix is not a match", ask.upsert_env("BB=1\n", "B", "9"), "BB=1\nB=9\n")

# write_local
p = TMP / "new" / "dir" / "token"
ask.write_local(str(p), "abc")
check("new file bytes", p.read_bytes(), b"abc")
check("new file mode", stat.S_IMODE(p.stat().st_mode), 0o600)
ask.write_local(str(p), "def\u00f1")
check("existing file bytes", p.read_bytes(), "def\u00f1".encode())
check("existing file mode", stat.S_IMODE(p.stat().st_mode), 0o600)
check("no temp files left", [x.name for x in p.parent.iterdir()], ["token"])

# destination parsing
check("env", ask.parse_dest("env:/srv/app/.env"), ("env", None, "/srv/app/.env"))
check("file", ask.parse_dest("file:/srv/app/token"), ("file", None, "/srv/app/token"))
check("ssh", ask.parse_dest("ssh:myserver:/srv/app/.env"), ("ssh", "myserver", "/srv/app/.env"))
check("ssh-file", ask.parse_dest("ssh-file:me@myserver:/srv/app/token"), ("ssh-file", "me@myserver", "/srv/app/token"))
check("gh", ask.parse_dest("gh:owner/repo"), ("gh", None, "owner/repo"))
for bad in ("ssh:-oProxyCommand=x:/a", "ssh-file:-o:/a", "env:relative/.env", "file:rel", "ssh:myserver:rel",
            "gh:owner", "gh:owner/repo/extra", "ftp:/x", "env:/a\nb", "env:"):
    check(f"rejects {bad!r}", rejects(bad), True)

# the script itself
bare_env = {"PATH": os.environ["PATH"]}
if sys.platform == "linux" and not ask.is_wsl():
    run = subprocess.run([sys.executable, str(SCRIPT), "API_TOKEN", "hint", f"env:{TMP}/x.env"],
                         env=bare_env, capture_output=True, text=True)
    check("unavailable exit", run.returncode, 3)
    check("unavailable text", run.stdout.startswith("UNAVAILABLE: no desktop window here"), True)
    check("nothing written", (TMP / "x.env").exists(), False)
run = subprocess.run([sys.executable, str(SCRIPT), "bad name", "hint", f"env:{TMP}/x.env"],
                     env=bare_env, capture_output=True, text=True)
check("invalid name exit", run.returncode, 2)
check("invalid name text", run.stdout.startswith("ERROR:"), True)
run = subprocess.run([sys.executable, str(SCRIPT), "API_TOKEN", "hint", "ssh:-oProxyCommand=x:/a"],
                     env=bare_env, capture_output=True, text=True)
check("invalid dest exit", run.returncode, 2)

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("OK")
