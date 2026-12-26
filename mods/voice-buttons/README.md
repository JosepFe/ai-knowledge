# voice-buttons

Two buttons above the Claude Code prompt:

- **Dictate**: click, speak, click **Stop and write**. The text goes into the prompt and is not sent. Whisper transcribes it on your computer; the audio stays in memory. Up to 5 minutes at a time.
- **Call**: runs `/voice call`, Claude Code's own voice call. That audio goes to Anthropic.

## Install

In Claude Code, with the `ai-knowledge` marketplace added:

```
/plugin install voice-buttons@ai-knowledge
```

Dictation works on Linux with `arecord` (package `alsa-utils`) and needs Whisper, about 900 MB. The first click on **Dictate** shows the command that installs it (`scripts/setup.sh`, no root). The call button needs nothing else.

Pick the dictation language (Spanish by default) in the `language` option.

## Uninstall

Remove the plugin and delete `~/.local/share/voice-buttons`.
