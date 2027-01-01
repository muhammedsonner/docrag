import { useCallback, useEffect, useRef, useState } from 'react'
import { transcribeAudio } from '../api/docrag.js'

const TARGET_SAMPLE_RATE = 16000
const WAVE_BAR_COUNT = 9
const IDLE_BARS = Array.from({ length: WAVE_BAR_COUNT }, () => 0.16)

function writeAscii(view, offset, str) {
  for (let i = 0; i < str.length; i += 1) {
    view.setUint8(offset + i, str.charCodeAt(i))
  }
}

function encodeWav16kMono(samples, sampleRate = TARGET_SAMPLE_RATE) {
  const buffer = new ArrayBuffer(44 + samples.length * 2)
  const view = new DataView(buffer)

  writeAscii(view, 0, 'RIFF')
  view.setUint32(4, 36 + samples.length * 2, true)
  writeAscii(view, 8, 'WAVE')
  writeAscii(view, 12, 'fmt ')
  view.setUint32(16, 16, true) // PCM alt chunk boyutu
  view.setUint16(20, 1, true) // PCM formatı
  view.setUint16(22, 1, true) // 1 kanal (mono)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true) // byte rate
  view.setUint16(32, 2, true) // block align
  view.setUint16(34, 16, true) // 16-bit PCM
  writeAscii(view, 36, 'data')
  view.setUint32(40, samples.length * 2, true)

  let offset = 44
  for (let i = 0; i < samples.length; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    offset += 2
  }

  return new Blob([buffer], { type: 'audio/wav' })
}

async function convertBlobToWav16k(blob) {
  const AudioCtx = window.AudioContext || window.webkitAudioContext
  const OfflineCtx =
    window.OfflineAudioContext || window.webkitOfflineAudioContext
  if (!AudioCtx || !OfflineCtx) {
    return blob
  }

  const arrayBuffer = await blob.arrayBuffer()
  const audioCtx = new AudioCtx()
  try {
    const decoded = await audioCtx.decodeAudioData(arrayBuffer)
    const targetLength = Math.max(
      1,
      Math.ceil(decoded.duration * TARGET_SAMPLE_RATE)
    )
    const offlineCtx = new OfflineCtx(1, targetLength, TARGET_SAMPLE_RATE)
    const source = offlineCtx.createBufferSource()
    source.buffer = decoded
    source.connect(offlineCtx.destination)
    source.start(0)
    const rendered = await offlineCtx.startRendering()
    return encodeWav16kMono(rendered.getChannelData(0), TARGET_SAMPLE_RATE)
  } finally {
    await audioCtx.close().catch(() => {})
  }
}

function mapMicError(err) {
  const name = err?.name || ''
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return 'Mikrofon izni reddedildi. Tarayıcı adres çubuğundaki kilit/mikrofon simgesinden izin verip tekrar dene.'
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return 'Bilgisayarda aktif bir mikrofon bulunamadı.'
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return 'Mikrofon şu an başka bir uygulama tarafından kullanılıyor.'
  }
  if (name === 'OverconstrainedError') {
    return 'Mikrofon ayarları desteklenmiyor.'
  }
  return err?.message || 'Mikrofon başlatılamadı.'
}

export function useVoiceRecorder({
  onTranscribed,
  onError,
  maxSeconds = 90,
} = {}) {
  const [status, setStatus] = useState('idle') // 'idle' | 'recording' | 'transcribing'
  const [elapsedSec, setElapsedSec] = useState(0)
  const [bars, setBars] = useState(IDLE_BARS)

  const recorderRef = useRef(null)
  const streamRef = useRef(null)
  const chunksRef = useRef([])
  const timerRef = useRef(null)
  const meterCtxRef = useRef(null)
  const rafRef = useRef(null)
  const cancelledRef = useRef(false)
  const onTranscribedRef = useRef(onTranscribed)
  const onErrorRef = useRef(onError)

  useEffect(() => {
    onTranscribedRef.current = onTranscribed
    onErrorRef.current = onError
  }, [onTranscribed, onError])

  const cleanupMedia = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
    if (meterCtxRef.current) {
      meterCtxRef.current.close().catch(() => {})
      meterCtxRef.current = null
    }
    if (timerRef.current !== null) {
      clearInterval(timerRef.current)
      timerRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop())
      streamRef.current = null
    }
    recorderRef.current = null
    setBars(IDLE_BARS)
  }, [])

  useEffect(() => {
    return () => {
      cancelledRef.current = true
      if (recorderRef.current && recorderRef.current.state !== 'inactive') {
        try {
          recorderRef.current.stop()
        } catch {
          // Sessizce temizle
        }
      }
      cleanupMedia()
    }
  }, [cleanupMedia])

  const stopRecording = useCallback(() => {
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    }
  }, [])

  const cancelRecording = useCallback(() => {
    cancelledRef.current = true
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    } else {
      cleanupMedia()
      setStatus('idle')
      setElapsedSec(0)
    }
  }, [cleanupMedia])

  const startRecording = useCallback(async () => {
    if (status !== 'idle') return

    if (!window.isSecureContext) {
      onErrorRef.current?.(
        'Tarayıcı mikrofon izni için güvenli bağlantı (localhost veya HTTPS) gerektirir.'
      )
      return
    }

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      onErrorRef.current?.('Bu tarayıcı ses kaydını desteklemiyor.')
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })

      streamRef.current = stream
      chunksRef.current = []
      cancelledRef.current = false

      const preferredTypes = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/mp4',
      ]
      const mimeType = preferredTypes.find(
        (t) =>
          typeof MediaRecorder.isTypeSupported === 'function' &&
          MediaRecorder.isTypeSupported(t)
      )

      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream)

      recorderRef.current = recorder

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          chunksRef.current.push(ev.data)
        }
      }

      recorder.onstop = async () => {
        const wasCancelled = cancelledRef.current
        const rawBlob = new Blob(chunksRef.current, {
          type: recorder.mimeType || 'audio/webm',
        })
        chunksRef.current = []
        cleanupMedia()
        setElapsedSec(0)

        if (wasCancelled || rawBlob.size === 0) {
          setStatus('idle')
          return
        }

        setStatus('transcribing')
        try {
          const wavBlob = await convertBlobToWav16k(rawBlob)
          const res = await transcribeAudio(wavBlob, 'dictation.wav')
          const cleanText = (res?.text || '').trim()
          if (cleanText) {
            onTranscribedRef.current?.(cleanText)
          } else {
            onErrorRef.current?.('Kayıtta anlaşılır konuşma algılanamadı.')
          }
        } catch (err) {
          onErrorRef.current?.(
            err?.message || 'Ses kaydı metne çevrilemedi.'
          )
        } finally {
          setStatus('idle')
        }
      }

      recorder.start(250)
      setStatus('recording')
      setElapsedSec(0)

      // Canlı ses dalgası ölçümü (Web Audio AnalyserNode)
      const AudioCtx = window.AudioContext || window.webkitAudioContext
      if (AudioCtx) {
        try {
          const meterCtx = new AudioCtx()
          const source = meterCtx.createMediaStreamSource(stream)
          const analyser = meterCtx.createAnalyser()
          analyser.fftSize = 128
          analyser.smoothingTimeConstant = 0.65
          source.connect(analyser)
          meterCtxRef.current = meterCtx

          const freqData = new Uint8Array(analyser.frequencyBinCount)
          // İnsan sesi frekans bandı bin'lerini simetrik 9 çubuğa dağıt
          const binMap = [2, 4, 7, 10, 14, 10, 7, 4, 2]
          const centerWeights = [0.55, 0.72, 0.88, 0.96, 1.0, 0.96, 0.88, 0.72, 0.55]
          let lastPaint = 0

          const tick = (now) => {
            if (!meterCtxRef.current) return
            if (now - lastPaint >= 55) {
              lastPaint = now
              analyser.getByteFrequencyData(freqData)
              const nextBars = binMap.map((binIdx, i) => {
                const raw = (freqData[binIdx] || 0) / 255
                // Sessizken minik bekleme seviyesi, konuştukça duyarlı yükseliş
                const boosted = Math.min(1, Math.pow(raw * 1.45, 0.85) * centerWeights[i])
                return Math.max(0.16, boosted)
              })
              setBars(nextBars)
            }
            rafRef.current = requestAnimationFrame(tick)
          }

          rafRef.current = requestAnimationFrame(tick)
        } catch {
          // Analyser başarısız olursa sessizce varsayılan çubuklarla devam et
        }
      }

      const startedAt = Date.now()
      timerRef.current = setInterval(() => {
        const sec = Math.floor((Date.now() - startedAt) / 1000)
        setElapsedSec(sec)
        if (sec >= maxSeconds) {
          stopRecording()
        }
      }, 500)
    } catch (err) {
      cleanupMedia()
      setStatus('idle')
      setElapsedSec(0)
      onErrorRef.current?.(mapMicError(err))
    }
  }, [status, maxSeconds, cleanupMedia, stopRecording])

  return {
    status,
    elapsedSec,
    bars,
    isRecording: status === 'recording',
    isTranscribing: status === 'transcribing',
    startRecording,
    stopRecording,
    cancelRecording,
  }
}
