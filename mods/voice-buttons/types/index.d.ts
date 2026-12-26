export type Phase = 'idle' | 'recording' | 'transcribing'

declare module 'claude-code' {
  interface PluginState {
    'voice-buttons': { phase: Phase }
  }
}
