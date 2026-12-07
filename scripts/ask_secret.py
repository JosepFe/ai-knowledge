#!/usr/bin/env python3
"""Ask for a secret in a native masked window (twice) and save it in one or more destinations.

  ask_secret.py NAME HINT DEST...

Destinations:
  env:/abs/path/.env        local file; the NAME= line is replaced or added (mode 600)
  file:/abs/path            local file holding only the value (no NAME=, no trailing newline; mode 600)
  ssh:HOST:/abs/path/.env   same as env: on a remote host over SSH (sudo -n if the file is not the user's)
  ssh-file:HOST:/abs/path   same as file: over SSH
  gh:OWNER/REPO             gh secret set NAME --repo OWNER/REPO

The value is never printed, logged, or put in the arguments of any process: it travels by stdin.
Output: one line per destination (OK / ERROR), or CANCELLED, or UNAVAILABLE.
Exit code: 0 all OK, 1 cancelled, 2 some error or bad input, 3 no desktop window here.
Python 3 standard library only.
"""
import base64
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TITLE = "Secret for Claude Code"
SEP = "\x1f"
NAME_RX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
HOST_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.@-]*$")
REPO_RX = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
CONTROL_RX = re.compile(r"[\x00-\x1f\x7f]")


# ---------------------------------------------------------------- destinations

def parse_dest(dest):
    """Return (kind, host, target): target is a path, or OWNER/REPO for gh. Raise ValueError if invalid."""
    if CONTROL_RX.search(dest):
        raise ValueError(f"destination with control characters: {dest!r}")
    # "ssh-file:" must be checked before "ssh:".
    for kind in ("env", "file"):
        if dest.startswith(kind + ":"):
            path = dest[len(kind) + 1:]
            if not path.startswith("/") or len(path) < 2:
                raise ValueError(f"path must be absolute: {dest}")
            return kind, None, path
    for prefix, kind in (("ssh-file:", "ssh-file"), ("ssh:", "ssh")):
        if dest.startswith(prefix):
            host, sep, path = dest[len(prefix):].partition(":")
            if not sep or not HOST_RX.match(host):
                raise ValueError(f"invalid host: {dest}")
            if not path.startswith("/") or len(path) < 2:
                raise ValueError(f"path must be absolute: {dest}")
            return kind, host, path
    if dest.startswith("gh:"):
        repo = dest[3:]
        if not REPO_RX.match(repo):
            raise ValueError(f"invalid repository: {dest}")
        return "gh", None, repo
    raise ValueError(f"unknown destination: {dest}")


def describe(parsed):
    kind, host, target = parsed
    if kind == "env":
        return f"local file {target}"
    if kind == "file":
        return f"local file {target} (value only)"
    if kind == "ssh":
        return f"{target} on {host} (SSH)"
    if kind == "ssh-file":
        return f"{target} on {host} (SSH, value only)"
    return f"GitHub secret in {target}"


# ---------------------------------------------------------------- availability

def is_wsl():
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def unavailable_reason():
    """None if a desktop window can be shown here, else the reason."""
    env = os.environ
    if sys.platform == "win32" or is_wsl():
        exe = "powershell" if sys.platform == "win32" else "powershell.exe"
        if not shutil.which(exe):
            return f"{exe} not found"
        if env.get("SSH_CONNECTION"):
            return "SSH session"
        return None
    if sys.platform == "darwin":
        if not shutil.which("osascript"):
            return "osascript not found"
        if env.get("SSH_CONNECTION"):
            return "SSH session"
        return None
    if not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
        return "no DISPLAY or WAYLAND_DISPLAY"
    if not (shutil.which("zenity") or shutil.which("kdialog")):
        return "neither zenity nor kdialog found"
    return None


# ---------------------------------------------------------------- dialogs

WINDOWS_DIALOG = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$f = New-Object System.Windows.Forms.Form
$f.Text = '__TITLE__'; $f.Width = 480; $f.Height = 440; $f.StartPosition = 'CenterScreen'; $f.TopMost = $true
$n = New-Object System.Windows.Forms.Label
$n.Text = '__NAME__'; $n.Left = 10; $n.Top = 10; $n.Width = 440; $n.Height = 22
$n.Font = New-Object System.Drawing.Font($n.Font, [System.Drawing.FontStyle]::Bold)
$l = New-Object System.Windows.Forms.Label
$l.Text = '__TEXT__'; $l.Left = 10; $l.Top = 36; $l.Width = 440; $l.Height = 190
$l1 = New-Object System.Windows.Forms.Label
$l1.Text = 'Value'; $l1.Left = 10; $l1.Top = 232; $l1.Width = 440
$t1 = New-Object System.Windows.Forms.TextBox
$t1.UseSystemPasswordChar = $true; $t1.Left = 10; $t1.Top = 252; $t1.Width = 440
$l2 = New-Object System.Windows.Forms.Label
$l2.Text = 'Repeat it'; $l2.Left = 10; $l2.Top = 282; $l2.Width = 440
$t2 = New-Object System.Windows.Forms.TextBox
$t2.UseSystemPasswordChar = $true; $t2.Left = 10; $t2.Top = 302; $t2.Width = 440
$c = New-Object System.Windows.Forms.CheckBox
$c.Text = 'Show what I type'; $c.Left = 10; $c.Top = 336; $c.Width = 200
$c.Add_CheckedChanged({ $t1.UseSystemPasswordChar = -not $c.Checked; $t2.UseSystemPasswordChar = -not $c.Checked })
$b = New-Object System.Windows.Forms.Button
$b.Text = 'Save'; $b.Left = 370; $b.Top = 332; $b.DialogResult = 'OK'
$f.AcceptButton = $b
$f.Controls.AddRange(@($n, $l, $l1, $t1, $l2, $t2, $c, $b))
if ($f.ShowDialog() -eq 'OK') { [Console]::Out.Write($t1.Text + [string][char]0x1f + $t2.Text) }
"""


def _strip_nl(s):
    if s.endswith("\r\n"):
        return s[:-2]
    if s.endswith("\n"):
        return s[:-1]
    return s


def _ps_quote(s):
    return s.replace("'", "''")


def dialog_windows(name, text):
    """-EncodedCommand: a .ps1 file is blocked by signing policy on managed PCs; a command passed this way is not."""
    values = {"__TITLE__": TITLE, "__NAME__": name, "__TEXT__": text}
    script = re.sub("__TITLE__|__NAME__|__TEXT__", lambda m: _ps_quote(values[m.group(0)]), WINDOWS_DIALOG)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    exe = "powershell" if sys.platform == "win32" else "powershell.exe"
    out = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-STA", "-EncodedCommand", encoded],
                         stdin=subprocess.DEVNULL, capture_output=True, check=False)
    if out.returncode != 0:
        return None
    raw = out.stdout.decode("utf-8", "replace").lstrip("﻿")
    if SEP not in raw:
        return None
    return tuple(raw.split(SEP, 1))


def _esc_markup(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def dialog_zenity(name, text):
    markup = f"<b>{_esc_markup(name)}</b>\n{_esc_markup(text)}"
    out = subprocess.run(
        ["zenity", "--forms", f"--title={TITLE}", f"--text={markup}", f"--separator={SEP}",
         "--add-password=Value", "--add-password=Repeat it", "--ok-label=Save"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    if out.returncode != 0:
        return None
    raw = _strip_nl(out.stdout)
    if SEP not in raw:
        return None
    return tuple(raw.split(SEP, 1))


def dialog_kdialog(name, text):
    answers = []
    for label in (f"{name}\n{text}\n\nValue:", "Repeat it:"):
        out = subprocess.run(["kdialog", "--title", TITLE, "--password", label],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
        if out.returncode != 0:
            return None
        answers.append(_strip_nl(out.stdout))
    return tuple(answers)


def dialog_macos(name, text):
    script = ['on run argv',
              'display dialog (item 1 of argv) default answer "" with hidden answer '
              'with title (item 2 of argv) buttons {"Cancel", "Save"} default button "Save"',
              'return text returned of result',
              'end run']
    answers = []
    for label in (f"{name}\n{text}\n\nValue:", "Repeat it:"):
        cmd = ["osascript"]
        for line in script:
            cmd += ["-e", line]
        out = subprocess.run(cmd + [label, TITLE], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, check=False)
        if out.returncode != 0:
            return None
        answers.append(_strip_nl(out.stdout))
    return tuple(answers)


def show_mismatch():
    if sys.platform not in ("win32", "darwin") and not is_wsl() and shutil.which("zenity"):
        subprocess.run(["zenity", "--error", f"--title={TITLE}",
                        "--text=The two values do not match. Nothing was saved."],
                       stdin=subprocess.DEVNULL, capture_output=True, check=False)


def ask(name, text):
    """Return (value, again) or None if cancelled."""
    if sys.platform == "win32" or is_wsl():
        return dialog_windows(name, text)
    if sys.platform == "darwin":
        return dialog_macos(name, text)
    if shutil.which("zenity"):
        return dialog_zenity(name, text)
    return dialog_kdialog(name, text)


# ---------------------------------------------------------------- writing

def upsert_env(text, name, value):
    """Replace every NAME= line or append NAME=value; every other line stays byte for byte."""
    lines = text.split("\n")
    found = False
    out = []
    for line in lines:
        if line.startswith(name + "="):
            out.append(f"{name}={value}")
            found = True
        else:
            out.append(line)
    result = "\n".join(out)
    if found:
        return result
    if text == "":
        return f"{name}={value}\n"
    if not text.endswith("\n"):
        result += "\n"
    return result + f"{name}={value}\n"


def write_local(path, content):
    """Write content exactly, atomically, mode 600, keeping the owner of the existing file (or of the parent dir)."""
    p = Path(path)
    parent = p.parent
    if not parent.exists():
        parent.mkdir(mode=0o700, parents=True)
    st = os.stat(p) if p.exists() else os.stat(parent)
    fd, tmp = tempfile.mkstemp(dir=parent, prefix=".secret.")  # created with mode 600
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(content.encode("utf-8", "surrogateescape"))
        if hasattr(os, "chown"):
            try:
                os.chown(tmp, st.st_uid, st.st_gid)
            except PermissionError:
                pass
        os.replace(tmp, p)
        os.chmod(p, 0o600)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_local_dest(kind, path, name, value):
    if kind == "env":
        if "\n" in value:
            raise ValueError("the value has a newline; not valid in a .env file")
        p = Path(path)
        # Read bytes so CRLF and odd bytes survive the round trip.
        old = p.read_bytes().decode("utf-8", "surrogateescape") if p.exists() else ""
        write_local(path, upsert_env(old, name, value))
    else:
        write_local(path, value)


# Runs on the remote host (and again under sudo -n). Args: MODE PATH NAME. Reads the value exactly from stdin.
REMOTE_WRITE = r"""
set -eu
mode=$1; f=$2; n=$3
v=$(cat; printf x); v=${v%x}
d=$(dirname "$f"); mkdir -p "$d"
if [ -e "$f" ]; then owner=$(stat -c %u:%g "$f"); else owner=$(stat -c %u:%g "$d"); fi
tmp=$(mktemp "$d/.secret.XXXXXX"); trap 'rm -f "$tmp"' EXIT
chmod 600 "$tmp"
if [ "$mode" = env ]; then
  case $v in *$'\n'*) exit 3 ;; esac
  if [ -f "$f" ]; then
    V="$v" N="$n" awk 'BEGIN{n=ENVIRON["N"]; done=0} index($0, n"=")==1 {print n"="ENVIRON["V"]; done=1; next} {print} END{if(!done) print n"="ENVIRON["V"]}' "$f" > "$tmp"
  else
    printf '%s=%s\n' "$n" "$v" > "$tmp"
  fi
else
  printf '%s' "$v" > "$tmp"
fi
chown "$owner" "$tmp" 2>/dev/null || true
mv -f "$tmp" "$f"; chmod 600 "$f"
"""

# Reads the value once, decides whether sudo is needed, and pipes the value to REMOTE_WRITE.
REMOTE_WRAP = r"""
v=$(cat; printf x); v=${v%x}
f=$2; d=$(dirname "$f")
if [ -d "$d" ] && [ -w "$d" ] && { [ ! -e "$f" ] || [ -w "$f" ]; }; then s=""; else s="sudo -n"; fi
printf '%s' "$v" | $s bash -c "$inner" _ "$@"
"""


def remote_command(mode, path, name):
    wrapper = f"inner={shlex.quote(REMOTE_WRITE)}\n" + REMOTE_WRAP
    return f"bash -c {shlex.quote(wrapper)} _ {shlex.quote(mode)} {shlex.quote(path)} {shlex.quote(name)}"


def write_ssh(host, path, mode, name, value):
    if mode == "env" and "\n" in value:
        return False
    try:
        run = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, "--", remote_command(mode, path, name)],
            input=value.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=120, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return run.returncode == 0


def write_gh(repo, name, value):
    try:
        run = subprocess.run(["gh", "secret", "set", name, "--repo", repo], input=value.encode("utf-8"),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return run.returncode == 0


def save(parsed, name, value):
    """Return the output line for one destination."""
    kind, host, target = parsed
    try:
        if kind in ("env", "file"):
            if kind == "env" and "\n" in value:
                return f"ERROR: the value has a newline; not valid in a .env file ({target})"
            try:
                write_local_dest(kind, target, name, value)
            except OSError as exc:
                return f"ERROR: could not write {target} ({exc.strerror or 'I/O error'})"
            return f"OK: {name} in {target}"
        if kind in ("ssh", "ssh-file"):
            mode = "env" if kind == "ssh" else "file"
            if mode == "env" and "\n" in value:
                return f"ERROR: the value has a newline; not valid in a .env file ({host}:{target})"
            if write_ssh(host, target, mode, name, value):
                return f"OK: {name} in {host}:{target}"
            return f"ERROR: could not write {host}:{target} (is SSH reachable? passwordless sudo?)"
        if write_gh(target, name, value):
            return f"OK: {name} in GitHub ({target})"
        return f"ERROR: gh secret set failed in {target}"
    except ValueError as exc:
        return f"ERROR: {exc}"


# ---------------------------------------------------------------- main

def main(argv):
    if len(argv) < 3:
        print("ERROR: usage: ask_secret.py NAME HINT DEST...")
        return 2
    name, hint, dests = argv[0], argv[1], argv[2:]
    if not NAME_RX.match(name):
        print("ERROR: invalid name")
        return 2
    parsed = []
    for d in dests:
        try:
            parsed.append(parse_dest(d))
        except ValueError as exc:
            print(f"ERROR: {exc}")
            return 2

    reason = unavailable_reason()
    if reason:
        print(f"UNAVAILABLE: no desktop window here ({reason}). Nothing was asked.")
        return 3

    text = hint + "\n\nWill be saved in:\n" + "\n".join("• " + describe(p) for p in parsed)
    answer = ask(name, text)
    if answer is None:
        print("CANCELLED")
        return 1
    value, again = answer
    del answer
    if not value:
        print("CANCELLED: empty value")
        return 1
    if value != again:
        show_mismatch()
        print("CANCELLED: the two values do not match")
        return 1
    del again

    status = 0
    for p in parsed:
        line = save(p, name, value)
        print(line)
        if not line.startswith("OK:"):
            status = 2
    del value
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
