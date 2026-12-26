# AI Knowledge

**Make Claude Code use — and grow — your own notes.**

A Claude Code plugin for knowledge management and research. Before researching, Claude searches your markdown notes; verified findings are saved back into them with a source, a date and a trust tag, and notes that go stale are re-checked. It also reports token use from past sessions, warns when a secret shows up in a tool's output or in the chat, and helps keep MCP tokens out of the chat.

Works with any folder of markdown notes. Notes, searches and reports stay on your machine; the only network calls are the optional MCP update check (npm, PyPI, Docker Hub, once a day) and the research you ask for.

Companion to [ai-kickstart](https://github.com/JosepFe/ai-kickstart), which is about building software.

## Install

Needs Claude Code and Python 3.8+ (no packages). The `mcp_updates` and `guard` hooks also need Node.js 18+. Inside Claude Code:

```
/plugin marketplace add JosepFe/ai-knowledge
/plugin install ai-knowledge@ai-knowledge
```

Then start a session and say `set up ai-knowledge`. The one-time questionnaire asks which folders to search, where new notes go, the language, your note format, what must never be saved, and which hooks to enable. It writes `~/.config/ai-knowledge/config.json` and runs a test search.

Until you configure it, the plugin only reminds Claude to suggest the setup.

## Use

```
do I have notes on <topic>?
research whether <tool> supports <feature>
compare <A> and <B> for <use case>, give me two opinions
```

When Claude saves a fact, it says so in one line: `Knowledge saved: <path>`.

## What it contains

| Name | Type | What it does |
|---|---|---|
| `setup` | skill | One-time questionnaire and test search |
| `knowledge-search` | skill | Keyword search over your notes, with health signals (weak searches, stale notes) |
| `research` | skill | Notes first, then sources, cross-check and a cited answer; saves what it verified |
| `save-knowledge` | skill | Saves a verified fact with source, date and trust tag; updates instead of duplicating |
| `knowledge-refresh` | skill | Re-verifies only notes past their review date or flagged `re-check` / `BROKEN` |
| `duel` | skill | Two independent opinions and a judge. About 3x the cost, so opt-in |
| `config-review` | skill | Mines past sessions for repeated work, corrections and token waste; ranked proposals |
| `usage-report` | skill | Tokens, time and processes from past sessions, with periods, versions and HTML |
| `release` | skill | Conventional commit messages without tool attribution; version bump, release notes and tag after your approval |
| `mcp-inventory` | skill | Which MCP servers are connected, whether their token exists, and what each token can do |
| `explorer` | agent | Haiku, read-only: reads docs, logs and repos, returns a short report |
| `implementer` | agent | Sonnet, files only (no Bash): writes code, config or diagrams from a closed brief |
| `verifier` | agent | Haiku: runs tests, lint, builds or gates and returns only what failed |
| `session-rules` | hook (SessionStart) | Adds a few short rules to each session (`session_rules`), and when to hand work to the agents above (`model_routing`) |
| `secret-scan` | hook (PostToolUse) | Warns `SECRET EXPOSED` when a token appears in a tool call or its output; logs it masked (`secret_scan`) |
| `prompt-secret` | hook (UserPromptSubmit) | Warns when a chat message seems to hold a password; logs only its length (`prompt_secret`) |
| `mcp-updates` | hook (SessionStart, node) | Says when a pinned MCP server in your private template has a newer release (`mcp_updates`) |
| `guard` | hook (PreToolUse, node), **off by default** | Denies infrastructure changes (`terraform apply`, `kubectl delete`, `helm upgrade`, Vault writes) and secret-file reads; asks before git, cloud and recursive-delete commands. It never approves anything (`guard`) |
| `rules/generic.md` | rules | Working rules that `setup` links into your rules folder |
| `pedir_secreto` | tool (hooks module) | Claude asks for a secret in a desktop window and saves it to `.env` files, files, SSH hosts or GitHub secrets without the value entering the chat; loads with the plugin. See [docs/mcp-and-secrets.md](docs/mcp-and-secrets.md) |
| `mods/secret-entry` | mod | `/secrets` panel to save one value into any file. See [docs/mcp-and-secrets.md](docs/mcp-and-secrets.md) |
| `mods/voice-buttons` | mod, installed apart | Buttons above the prompt to dictate and to call Claude. See [its README](mods/voice-buttons/README.md) |

Trust tags on saved facts: `verified YYYY-MM-DD`, `from <source> YYYY-MM-DD`, `re-check`, `BROKEN YYYY-MM-DD: why`.

## Models

The main session plans, decides and reviews, so run it on your strongest model. With `model_routing` on, each session is told to hand research to `explorer` (Haiku), decided multi-file changes to `implementer` (Sonnet) and long test runs to `verifier` (Haiku), and to keep one- or two-file work in the main session. This lowers cost when a subagent reads a lot and returns a little; for small tasks a subagent costs more, because it starts without the conversation. Compare the cost per model with `usage-report` before and after.

## Configuration

Settings live in `~/.config/ai-knowledge/config.json`. The full list is in [config.example.json](config.example.json). The keys you are most likely to change:

| Key | Meaning |
|---|---|
| `knowledge_dirs` | Folders with your notes, searched recursively |
| `default_notes_dir` | Where new notes go when nothing fits |
| `notes_language`, `note_conventions` | Language and layout of your notes |
| `save_with` | Your own skill that writes notes your way |
| `extra_rules` | Your own always-on rules |
| `weak_score`, `weak_ratio`, `min_coverage` | When a search counts as a knowledge gap |
| `session_rules`, `model_routing`, `secret_scan`, `prompt_secret`, `mcp_updates`, `guard` | Turn each hook on or off (`guard` is off unless set to `true`) |
| `guard_require_aws_profile` | With `guard` on: deny AWS CLI calls without `--profile` |
| `security_note` | A note where the secret hooks also log what to rotate (type and last 4 characters) |

## Privacy

- `~/.config/ai-knowledge/config.json`: your settings.
- `~/.local/state/ai-knowledge/searches.log`: your search queries and scores.
- `~/.local/state/ai-knowledge/exposed-secrets.log`: type and last 4 characters (or the length, for a password typed in the chat) of an exposed secret. Never the value.
- `~/.local/state/ai-knowledge/usage-report.html`: the usage report, when you ask for it.

Claude writes to your notes only verified facts, and announces each one. Changes to skills, hooks or rules are proposed and need your approval.

## Command-line tools

```bash
K=$(ls -d ~/.claude/plugins/cache/ai-knowledge/ai-knowledge/*/scripts | tail -1)   # $CLAUDE_CONFIG_DIR instead of ~/.claude if you set it
python3 $K/kb.py <keywords>               # search
python3 $K/kb.py --misses 30              # weak searches in the last 30 days
python3 $K/kb.py --stale 180              # notes not reviewed recently
python3 $K/usage.py 2026-11-01 --md       # tokens and time since a date (numbers only)
```

## Tests

```bash
python3 hooks/test_hooks.py   # secret hooks and kb.py sections
node hooks/test_guard.js      # guard decisions
claude plugin eval evals/     # skills, end to end (see evals/README.md)
```

## Updating and uninstalling

```
/plugin marketplace update ai-knowledge
/plugin uninstall ai-knowledge@ai-knowledge
```

Uninstalling keeps your notes and `~/.config/ai-knowledge/`. Delete those folders too if you want everything gone.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "installed but not configured" | Run "set up ai-knowledge" |
| Searches find nothing useful | Use the words your notes use, in their language; check `knowledge_dirs` |
| Too many `WEAK` searches, or none | Adjust `weak_score` or `min_coverage`; `kb.py --misses` shows the history |
| `SECRET EXPOSED` on an example token | Expected with example text that looks real; rotate only if the token was real |
| "`node` is not on the PATH" at session start | Install Node.js 18+, or turn off `mcp_updates` and `guard` |
| Hooks not running | `python3` must be on the `PATH` Claude Code sees; restart the session |
| Usage report misses sessions | It reads `~/.claude` and `$CLAUDE_CONFIG_DIR`; another profile folder is not seen |

## License

[MIT](LICENSE)
