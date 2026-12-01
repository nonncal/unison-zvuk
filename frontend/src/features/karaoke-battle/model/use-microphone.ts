import { useCallback, useEffect, useRef, useState } from 'react'
import { endRecordingSession, startRecordingSession } from '@/shared/lib/audio-session'
import { frame, rms, type VoiceFrame } from '../lib/voice'

export type MicState = 'off' | 'starting' | 'on' | 'denied'

/** Microphone analyser. The voice stays in the browser: nothing is recorded or sent. */
export function useMicrophone() {
  const [state, setState] = useState<MicState>('off'),
    parts = useRef<{
      stream: MediaStream
      context: AudioContext
      analyser: AnalyserNode
      buffer: Float32Array<ArrayBuffer>
    } | null>(null),
    generation = useRef(0)

  const stop = useCallback(() => {
    // A permission prompt still open when we stop must not leave the mic running.
    generation.current++
    const current = parts.current
    parts.current = null
    current?.stream.getTracks().forEach((track) => track.stop())
    void current?.context.close().catch(() => undefined)
    endRecordingSession()
    setState('off')
  }, [])

  const start = useCallback(async () => {
    if (parts.current) return
    const started = ++generation.current
    setState('starting')
    startRecordingSession()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        // Echo cancellation keeps the song from the speakers out of the score.
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: false },
      })
      if (started !== generation.current) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }
      const context = new AudioContext()
      const analyser = context.createAnalyser()
      analyser.fftSize = 2048
      context.createMediaStreamSource(stream).connect(analyser)
      parts.current = {
        stream,
        context,
        analyser,
        buffer: new Float32Array(analyser.fftSize),
      }
      setState('on')
    } catch {
      if (started !== generation.current) return // A newer start owns the session and state.
      endRecordingSession()
      setState('denied')
    }
  }, [])

  /** One analysis frame of the current microphone input. */
  const read = useCallback((): (VoiceFrame & { level: number }) | null => {
    const current = parts.current
    if (!current) return null
    current.analyser.getFloatTimeDomainData(current.buffer)
    return {
      ...frame(current.buffer, current.context.sampleRate),
      level: Math.min(1, rms(current.buffer) * 8),
    }
  }, [])

  useEffect(() => stop, [stop])
  return { state, start, stop, read }
}
