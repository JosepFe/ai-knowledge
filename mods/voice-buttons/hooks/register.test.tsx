import { expect, test } from 'claude-code/testing'

const BAND = {
  plugin: 'voice-buttons',
  component: 'AbovePrompt',
  surface: 'terminal',
  props: { hasSurvey: false },
} as never

// A fake process: when its input closes it prints the text and exits.
const prepare = (on: any, output: { text: string; code: number }) => {
  const seen = { fills: [] as string[], toasts: [] as string[], argv: [] as string[], finish: () => {}, closed: false }
  const ended = new Promise<void>(r => (seen.finish = r))
  let reads = 0
  on('process.hookEnv', () => ({ value: { CLAUDE_PLUGIN_ROOT: '/mod' } }))
  on('process.open', (_: unknown, e: any) => { seen.argv = [...e.argv]; return { value: { token: 'child' } } })
  on('process.end', () => { seen.finish(); return { value: undefined } })
  on('process.close', () => { seen.closed = true; seen.finish(); return { value: undefined } })
  on('process.read', async () => {
    await ended
    reads += 1
    return reads === 1 && !seen.closed
      ? { value: { stream: output.code ? 'stderr' : 'stdout', text: output.text } }
      : { value: { exit: { code: seen.closed ? null : output.code, signal: null } } }
  })
  on('prompt.fill', (_: unknown, e: any) => { seen.fills.push(`${e.mode}:${e.text}`); return { isFilled: true } })
  on('ui.toast', (_: unknown, e: any) => { seen.toasts.push(JSON.stringify(e)); return { value: undefined } })
  return seen
}

const until = async (ui: any, key: string) => {
  for (let i = 0; i < 100; i++) {
    if (await ui.find({ key })) return
    await Promise.resolve()
  }
  throw new Error(`not shown: ${key}`)
}

test('Call runs /voice call', async ($, on) => {
  const runs: string[] = []
  on('command.run', (_, e) => {
    runs.push(`${e.command} ${e.args}`)
    return { text: '' }
  })
  const ui = await $.ui.mount(BAND)
  await ui.press({ key: 'call' })
  expect(runs).toEqual(['voice call'])
  await ui.unmount()
})

test('Dictate records, stops and writes without sending', async ($, on) => {
  const seen = prepare(on, { text: 'hola qué tal\n', code: 0 })
  const ui = await $.ui.mount(BAND)
  await ui.press({ key: 'dictate' })
  await until(ui, 'stop')
  await ui.press({ key: 'stop' })
  await until(ui, 'dictate')
  expect(seen.argv).toEqual(['sh', '/mod/scripts/dictate.sh', 'es'])
  expect(seen.fills).toEqual(['insert:hola qué tal '])
  await ui.unmount()
})

test('Cancel writes nothing', async ($, on) => {
  const seen = prepare(on, { text: 'nada', code: 0 })
  const ui = await $.ui.mount(BAND)
  await ui.press({ key: 'dictate' })
  await until(ui, 'stop')
  await ui.press({ key: 'cancel' })
  await until(ui, 'dictate')
  expect(seen.closed).toBe(true)
  expect(seen.fills).toEqual([])
  await ui.unmount()
})

test('a failure shows a toast and the buttons come back', async ($, on) => {
  const seen = prepare(on, { text: 'sin micrófono\n', code: 1 })
  const ui = await $.ui.mount(BAND)
  await ui.press({ key: 'dictate' })
  await until(ui, 'stop')
  await ui.press({ key: 'stop' })
  await until(ui, 'dictate')
  expect(seen.fills).toEqual([])
  expect(seen.toasts.join()).toContain('sin micrófono')
  await ui.unmount()
})
