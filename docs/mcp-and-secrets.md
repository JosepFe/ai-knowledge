# MCP servers, secrets and a new machine

## Where things live

- **Tokens**: `~/.config/ai-knowledge/local/mcp/<server>.env`, one file per MCP server, mode 600, in a folder with mode 700 that `setup` creates outside any repo. With the `guard` hook on, the agent cannot read this folder.
- **Server list**: `~/.config/ai-knowledge/local/mcp/mcp.template.jsonc`, a private file with a `servers` object (each entry has `command` and `args`, with the version pinned). The `mcp-updates` hook reads it once a day and tells you when a pinned server has a newer release (it asks npm, PyPI and Docker Hub; turn it off with `"mcp_updates": false`). An optional `secret` object per server gives the `/secrets` panel a button for its token:

```jsonc
{
  "servers": {
    "gitlab": {
      "command": "npx", "args": ["@example/gitlab-mcp@1.2.3"],
      "secret": { "var": "GITLAB_PERSONAL_ACCESS_TOKEN", "info": "GitLab: personal access token, read_api" }
      // also: "base64_user": true stores base64(":value"); "also": "OTHER_VAR" writes the value under a second name
    }
  }
}
```
- **Claude Code**: the servers you actually use are registered with `claude mcp add` (user scope).

## Checking MCP servers

`scripts/mcp_status.py` is read-only. It lists the servers in the template and in Claude Code, and whether each token file exists. It never reads or prints a token. Without a template it lists the servers in Claude Code only.

```bash
python3 $K/mcp_status.py
```

## Checklist for a new computer

1. Install this plugin and run "set up ai-knowledge" to write this machine's paths and create the private folders.
2. Copy your private template to `~/.config/ai-knowledge/local/mcp/` (it holds no secrets).
3. Register each server with `claude mcp add` and save its token with `/secrets`. Tokens are never copied between machines.
4. Restart the session and run `/mcp`. `mcp_status.py` should show `yes` in every column for the servers you use.

## Secret entry panel (`mods/secret-entry`)

A Claude Code mod, not a skill. It adds `/secrets`, a panel that saves one value into any file, for example a project's `.env`:

1. Type the file path (absolute, WSL form such as `/mnt/c/...`).
2. Type the variable name.
3. Paste the value and press Enter.

Only that variable changes; the other lines are kept, and the file is set to mode 600. The value never goes through the chat.

- The MCP buttons come from the `secret` objects of your private template (none in this repo) and fill the file and variable for a token in `~/.config/ai-knowledge/local/mcp/<server>.env`.
- The value field shows what you type. Use the terminal script for anything you would rather not see on screen.
- Loading it needs the mods setting turned on in Claude Code. Claude asks once.

## `pedir_secreto` tool

A tool that loads with the plugin (`hooks/register.ts`, declared in `hooks/hooks.json`). When Claude needs a password, token, email list or any `.env` value, it calls `pedir_secreto` instead of asking in the chat. A desktop window asks you for the value twice (masked) and saves it; the value never goes through the conversation, and Claude only gets one `OK` / `ERROR` line per destination.

Claude passes a variable name, a short hint and one or more destinations:

| Destination | Result |
|---|---|
| `env:/srv/app/.env` | Local file: the `API_TOKEN=` line is replaced or added; mode 600 |
| `file:/srv/app/token` | Local file holding only the value (no name, no trailing newline); mode 600 |
| `ssh:myserver:/srv/app/.env` | Same as `env:` on a remote host over SSH (alias from `~/.ssh/config`; uses `sudo -n` if the file is not yours) |
| `ssh-file:myserver:/srv/app/token` | Same as `file:` over SSH |
| `gh:owner/repo` | `gh secret set API_TOKEN --repo owner/repo` |

Existing files keep their owner. The script is `scripts/ask_secret.py` (Python 3, no packages); the value travels by stdin only, never in a command line.

Window by system: WSL or Windows (PowerShell form, with a "Show what I type" box), macOS (`osascript`), Linux (`zenity`, or `kdialog` if there is no zenity). The window waits up to 10 minutes.

- **CANCELLED**: you closed the window, left it empty or the two values did not match. Nothing was saved; Claude asks in the chat what you prefer.
- **UNAVAILABLE**: there is no desktop window here (an SSH session, no `DISPLAY`, or no dialog tool). Nothing was asked. Claude tells you and asks how you want to provide the value, for example writing it to the file yourself. It never asks you to paste the secret in the chat.

`/secrets` (the mod above) stays as the manual panel for when you want to save a value yourself.
