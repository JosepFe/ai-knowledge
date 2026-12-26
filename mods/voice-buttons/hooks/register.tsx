import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Phase } from '../types'

const ES = {
  dictate: '🎤 Dictar', call: '📞 Llamar', stop: '⏹ Parar y escribir', cancel: 'Cancelar',
  recording: '● Grabando', transcribing: 'Transcribiendo…', nothing: 'No he oído nada',
  notFilled: 'No he podido escribirlo', failed: 'Falló el dictado', noCall: 'No se pudo iniciar la llamada',
}
const EN: typeof ES = {
  dictate: '🎤 Dictate', call: '📞 Call', stop: '⏹ Stop and write', cancel: 'Cancel',
  recording: '● Recording', transcribing: 'Transcribing…', nothing: 'I heard nothing',
  notFilled: 'Could not write it', failed: 'Dictation failed', noCall: 'Could not start the call',
}
const phase = atom({ plugin: 'voice-buttons', key: 'phase' } as const, 'idle' as Phase)

type ChildToken = Awaited<ReturnType<EngineInterface['process']['open']>>['token']

let child: ChildToken | undefined
let cancelled = false

const dictate = async ($: EngineInterface, language: string, words: typeof ES) => {
  if (child !== undefined) return
  cancelled = false
  let text = ''
  let error = ''

  try {
    const { CLAUDE_PLUGIN_ROOT } = await $.process.hookEnv()
    const opened = await $.process.open({
      argv: ['sh', `${CLAUDE_PLUGIN_ROOT}/scripts/dictate.sh`, language],
    })
    child = opened.token
    await update($, phase, () => 'recording')

    for (;;) {
      const piece = await $.process.read({ token: child })
      if ('exit' in piece) {
        if (piece.exit.code !== 0 && !cancelled) {
          throw new Error(error.trim().split('\n').pop() || words.failed)
        }
        break
      }
      if (!('text' in piece)) continue
      if (piece.stream === 'stdout') text += piece.text
      else error += piece.text
    }

    if (cancelled) return
    if (text.trim() === '') {
      $.ui.toast(words.nothing)
      return
    }
    const { isFilled } = await $.prompt.fill({ text: `${text.trim()} `, mode: 'insert' })
    if (!isFilled) $.ui.toast(`${words.notFilled}: ${text.trim()}`)
  } catch (failure) {
    if (!cancelled) $.ui.toast(`${words.failed}: ${failure instanceof Error ? failure.message : String(failure)}`)
  } finally {
    child = undefined
    await update($, phase, () => 'idle')
  }
}

const stop = async ($: EngineInterface) => {
  if (child === undefined) return
  await update($, phase, () => 'transcribing')
  await $.process.end({ token: child })
}

const cancel = async ($: EngineInterface) => {
  if (child === undefined) return
  cancelled = true
  await $.process.close({ token: child })
}

export const register: Register = (on, options) => {
  const language = typeof options.language === 'string' ? options.language : 'es'
  const words = language === 'es' ? ES : EN

  // A reload kills the recording: back to the idle buttons.
  on('session.start', async ($, e, next) => {
    await update($, phase, () => 'idle')
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) {
      return next(e)
    }

    const { Box, Button, Text } = $.ui.resolve(e)
    const now = await read($, phase)

    if (now !== 'idle') {
      return (
        <Box gap={1}>
          {now === 'recording' ? (
            <Button key="stop" label={words.stop} variant="primary" onPress={() => stop($)} />
          ) : (
            <Text dimColor>{words.transcribing}</Text>
          )}
          <Button key="cancel" label={words.cancel} onPress={() => cancel($)} />
          {now === 'recording' ? <Text color="error">{words.recording}</Text> : null}
        </Box>
      )
    }

    return (
      <Box gap={1}>
        <Button
          key="dictate"
          label={words.dictate}
          variant="primary"
          onPress={() => {
            // Not awaited: the recording outlives the press.
            void dictate($, language, words)
          }}
        />
        <Button
          key="call"
          label={words.call}
          onPress={async () => {
            try {
              await $.command.run({ command: 'voice', args: 'call' })
            } catch (failure) {
              $.ui.toast(`${words.noCall}: ${String(failure)}`)
            }
          }}
        />
      </Box>
    )
  })
}
