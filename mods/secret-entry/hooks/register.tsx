import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

const PANE = 'secret-entry'
// The native dialog script ships with the installed ai-knowledge plugin; its folder is read from Claude Code's plugin list
// (in the active profile: CLAUDE_CONFIG_DIR, or ~/.claude).
const FIND_DIALOG = [
  'import json, os, pathlib',
  "d = pathlib.Path(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'))",
  "e = json.loads((d / 'plugins' / 'installed_plugins.json').read_text())['plugins']['ai-knowledge@ai-knowledge'][0]",
  "print(pathlib.Path(e['installPath']) / 'scripts' / 'secret_dialog.py')",
].join('\n')

// MCP presets come from the private template (~/.config/ai-knowledge/local/mcp/mcp.template.jsonc), never from this repo:
// each server with a "secret" object ({ "var", "info", "base64_user", "also" }) gets a button.
const READ_PRESETS = [
  'import json, os, re, pathlib',
  "t = pathlib.Path(os.path.expanduser('~/.config/ai-knowledge/local/mcp/mcp.template.jsonc'))",
  "s = json.loads(re.sub(r'(?m)^\\s*//.*$', '', t.read_text())).get('servers', {}) if t.exists() else {}",
  "print(json.dumps([dict(label=k, **v['secret']) for k, v in s.items() if isinstance(v.get('secret'), dict) and v['secret'].get('var')]))",
].join('\n')

type Preset = { label: string; var: string; info?: string; base64_user?: boolean; also?: string }

const target = atom({ plugin: 'secret-entry', key: 'target' } as const, '', { shape: 'target-1' })
const name = atom({ plugin: 'secret-entry', key: 'name' } as const, '', { shape: 'name-1' })
const status = atom({ plugin: 'secret-entry', key: 'status' } as const, '', { shape: 'status-1' })
// Home folder, read once when the session starts: rendering must not run processes.
const home = atom({ plugin: 'secret-entry', key: 'home' } as const, '', { shape: 'home-1' })
// Path of secret_dialog.py, also read once at session start.
const dialog = atom({ plugin: 'secret-entry', key: 'dialog' } as const, '', { shape: 'dialog-1' })
// MCP presets as JSON, read once at session start from the private template.
const presets = atom({ plugin: 'secret-entry', key: 'presets' } as const, '[]', { shape: 'presets-1' })

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'secrets',
      description: 'Guardar un secreto en un fichero (token de MCP o variable de un .env) en una ventana segura',
    })
    const found = await $.process.run(['printenv', 'HOME'])
    await update($, home, () => found.stdout.trim())
    const script = await $.process.run(['python3', '-c', FIND_DIALOG])
    await update($, dialog, () => (script.exitCode === 0 ? script.stdout.trim() : ''))
    const foundPresets = await $.process.run(['python3', '-c', READ_PRESETS])
    await update($, presets, () => (foundPresets.exitCode === 0 ? foundPresets.stdout.trim() || '[]' : '[]'))
    void $.ui.open({ id: PANE, title: 'Secretos' })

    return next(e)
  })

  on('command.run', { command: 'secrets' }, async $ => {
    await $.ui.open({ id: PANE, title: 'Secretos' })

    return { text: 'Panel de secretos abierto.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Button, Input, Text } = $.ui.resolve(e)
    const file = await read($, target)
    const key = await read($, name)
    const message = await read($, status)
    const dir = `${await read($, home)}/.config/ai-knowledge/local/mcp`
    const dialogScript = await read($, dialog)
    const PRESETS: Preset[] = JSON.parse(await read($, presets))

    // The value is never typed in the panel: it is always asked in the secure dialog.
    const askWithDialog = async () => {
      if (file === '' || key === '') return update($, status, () => 'Indica el archivo y la variable antes.')
      if (dialogScript === '') return update($, status, () => 'No encuentro secret_dialog.py: ¿está instalado el plugin ai-knowledge?')
      const preset = PRESETS.find(p => file === `${dir}/${p.label}.env`)
      const service = preset?.info || 'Variable de un fichero de entorno.'
      const label = `${service}\nArchivo: ${file}\nVariable: ${key}\nPega el valor y pulsa Guardar.`
      const args = ['python3', dialogScript,'--detach', '--file', file, '--key', key, '--label', label]
      if (preset?.base64_user) args.push('--base64-user')
      if (preset?.also) args.push('--also', preset.also)
      const run = await $.process.run(args)
      update($, status, () => (run.exitCode === 0 ? run.stdout.trim() : `No se guardó: ${run.stderr.trim() || 'cancelado'}`))
    }

    return (
      <Box flexDirection="column">
        <Text>{PRESETS.length ? 'Preajustes MCP (rellenan archivo y variable):' : 'Sin preajustes MCP: añade "secret" a los servidores de tu plantilla privada.'}</Text>
        <Box flexDirection="row">
          {PRESETS.map(p => (
            <Button
              key={p.label}
              onPress={() => {
                update($, target, () => `${dir}/${p.label}.env`)
                update($, name, () => p.var)
              }}
            >
              {p.label}
            </Button>
          ))}
        </Box>
        <Input
          key="target"
          label="Archivo"
          value={file}
          placeholder="ruta absoluta, p. ej. /mnt/c/Repos/mi-proyecto/.env"
          onSubmit={v => update($, target, () => v.trim())}
        />
        <Input
          key="name"
          label="Variable"
          value={key}
          placeholder="NOMBRE_DE_LA_VARIABLE"
          onSubmit={v => update($, name, () => v.trim())}
        />
        <Button variant="primary" onPress={() => askWithDialog()}>Pedir el valor en ventana segura</Button>
        {message !== '' && <Text dimColor>{message}</Text>}
        <Button role="dismiss" onPress={() => $.ui.close({ id: PANE })}>Cerrar</Button>
      </Box>
    )
  })
}
