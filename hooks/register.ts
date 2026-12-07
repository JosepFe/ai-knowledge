import type { Register } from 'claude-code'

const TOOL = 'pedir_secreto'

const DESCRIPTION = `Asks the person for a secret or personal value (password, token, email list, any .env value or GitHub secret) in a desktop window and stores it in the given destinations without the value going through the conversation: you never see it.

Use it ALWAYS when you need the person to enter a value like that, instead of asking in the chat or telling them to edit the file by hand. Do not use it for values that are neither secret nor personal.

Destinations (one or more; the value is entered once and written to all of them):
- "env:/abs/path/.env": local file. Replaces the NAME= line or adds it; the file ends up with mode 600.
- "file:/abs/path": local file holding only the value (no NAME=, no trailing newline); mode 600.
- "ssh:HOST:/abs/path/.env": same as env: on a remote host over SSH (alias from ~/.ssh/config). SSH must be reachable. Uses sudo -n if the file is not the user's.
- "ssh-file:HOST:/abs/path": same as file: over SSH.
- "gh:OWNER/REPO": gh secret set NAME --repo OWNER/REPO.
Existing files keep their owner.

The window shows the person the name, your explanation and the destinations, and asks for the value twice. It waits up to 10 minutes. It returns one line per destination (OK / ERROR) or CANCELLED, never the value. If it returns CANCELLED, do not insist: ask in the chat what they prefer. If it returns UNAVAILABLE (no desktop window here, e.g. an SSH session or no dialog tool), nothing was asked: tell the person and ask in the chat how they want to provide it (for example, they write it to the file themselves). Never ask them to paste the secret in the chat.`

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await $.tool.register({
      name: TOOL,
      description: DESCRIPTION,
      isDeferred: false,
      inputSchema: {
        type: 'object',
        properties: {
          name: {
            type: 'string',
            pattern: '^[A-Za-z_][A-Za-z0-9_]*$',
            description: 'Name of the variable or secret, e.g. API_TOKEN.',
          },
          hint: {
            type: 'string',
            description: 'One or two sentences for the person: what it is and its format (e.g. "Emails separated by commas, no spaces").',
          },
          destinations: {
            type: 'array',
            minItems: 1,
            items: { type: 'string', pattern: '^(env:/.+|file:/.+|ssh:[^:]+:/.+|ssh-file:[^:]+:/.+|gh:[^/]+/[^/]+)$' },
            description: 'Destinations: "env:/path", "file:/path", "ssh:HOST:/path", "ssh-file:HOST:/path" or "gh:OWNER/REPO".',
          },
        },
        required: ['name', 'hint', 'destinations'],
      },
    })
    return started
  })

  on('tool.run', { tool: 'mcp__ai-knowledge__pedir_secreto' }, async ($, e) => {
    const input = e as unknown as { name: string; hint: string; destinations: string[] }
    const root = (await $.process.hookEnv()).CLAUDE_PLUGIN_ROOT
    $.ui.status(`Waiting for ${input.name} in the desktop window…`)
    try {
      const ran = await $.process.run(
        ['python3', `${root}/scripts/ask_secret.py`, input.name, input.hint, ...input.destinations],
        { timeoutMs: 600_000 },
      )
      const text = ran.stdout.trim() || `Finished with exit code ${ran.exitCode} and no output.`
      return { result: text }
    } catch {
      return { result: 'CANCELLED: the window was not answered in 10 minutes or could not be opened.' }
    } finally {
      $.ui.status(undefined)
    }
  }).catch(() => ({ result: 'ERROR: the pedir_secreto tool failed before opening the window. Nothing was saved.' }))
}
