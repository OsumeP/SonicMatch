// Reconocimiento desde un archivo: el navegador decodifica el audio (MP3, WAV,
// FLAC, OGG, M4A… según lo que soporte) y envía solo un fragmento de 10 s en
// WAV PCM mono (~0.9 MB). Así:
//   - no se sube la canción completa (Vercel limita las peticiones a 4.5 MB y la
//     API acepta grabaciones de 1–30 s);
//   - el servidor no necesita FFmpeg (en Vercel no hay).
// Se decodifica a 44.1 kHz, la frecuencia de trabajo del sistema: con archivos a
// 44.1 kHz (casi todos los MP3) no hay remuestreo en el navegador.

import { encodeWav } from "./wav";

export const FILE_CLIP_S = 10; // RF4: 5–10 s
export const MIN_CLIP_S = 1; // mínimo que acepta la API
const DECODE_RATE = 44100;

export interface FileClip {
  wav: Blob;
  startS: number; // inicio del fragmento dentro del archivo
  durationS: number; // duración del fragmento enviado
  fileDurationS: number;
}

/** Ventana de `clipS` segundos centrada en el archivo (la parte central suele
 *  tener más energía que la intro o el final). Si el archivo es más corto, todo. */
export function clipWindow(fileDurationS: number, clipS = FILE_CLIP_S): { startS: number; durationS: number } {
  if (fileDurationS <= clipS) return { startS: 0, durationS: fileDurationS };
  return { startS: (fileDurationS - clipS) / 2, durationS: clipS };
}

/** Promedio de los canales entre las muestras [start, end). */
export function mixToMono(channels: Float32Array[], start: number, end: number): Float32Array {
  const out = new Float32Array(Math.max(0, end - start));
  for (const ch of channels) for (let i = 0; i < out.length; i++) out[i] += ch[start + i];
  if (channels.length > 1) for (let i = 0; i < out.length; i++) out[i] /= channels.length;
  return out;
}

export async function clipFromFile(file: File, clipS = FILE_CLIP_S): Promise<FileClip> {
  const data = await file.arrayBuffer();
  let audio: AudioBuffer;
  try {
    // OfflineAudioContext: decodifica sin abrir el dispositivo de audio
    audio = await new OfflineAudioContext(1, 1, DECODE_RATE).decodeAudioData(data);
  } catch {
    throw new Error(
      `El navegador no pudo leer «${file.name}». Prueba con MP3 o WAV (OGG y FLAC no funcionan en todos los navegadores).`,
    );
  }
  if (audio.duration < MIN_CLIP_S) throw new Error(`El archivo dura ${audio.duration.toFixed(1)} s; se necesita al menos ${MIN_CLIP_S} s.`);

  const { startS, durationS } = clipWindow(audio.duration, clipS);
  const start = Math.floor(startS * audio.sampleRate);
  const end = Math.min(audio.length, start + Math.round(durationS * audio.sampleRate));
  const channels = Array.from({ length: audio.numberOfChannels }, (_, c) => audio.getChannelData(c));
  const mono = mixToMono(channels, start, end);
  return {
    wav: new Blob([encodeWav(mono, audio.sampleRate)], { type: "audio/wav" }),
    startS,
    durationS: mono.length / audio.sampleRate,
    fileDurationS: audio.duration,
  };
}
