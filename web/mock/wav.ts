/** Placeholder sound: a soft hum per speaker, so playback can be exercised without speech. */

const RATE = 8000;

export interface Hum {
  start: number;
  end: number;
  pitch: number;
}

export function hum(pieces: Hum[], seconds: number): Uint8Array<ArrayBuffer> {
  const count = Math.ceil(seconds * RATE);
  const buffer = new ArrayBuffer(44 + count);
  const view = new DataView(buffer);
  const ascii = (offset: number, text: string) =>
    Array.from(text, (letter, i) => view.setUint8(offset + i, letter.charCodeAt(0)));
  ascii(0, "RIFF");
  view.setUint32(4, 36 + count, true);
  ascii(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true);
  view.setUint32(28, RATE, true);
  view.setUint16(32, 1, true);
  view.setUint16(34, 8, true);
  ascii(36, "data");
  view.setUint32(40, count, true);
  const samples = new Uint8Array(buffer, 44).fill(128);
  for (const { start, end, pitch } of pieces) {
    const last = Math.min(count, Math.floor(end * RATE));
    for (let i = Math.floor(start * RATE); i < last; i += 1) {
      const t = i / RATE;
      const syllables = 0.5 + 0.5 * Math.sin(2 * Math.PI * 3.6 * t);
      samples[i] = 128 + Math.round(18 * syllables * Math.sin(2 * Math.PI * pitch * t));
    }
  }
  return new Uint8Array(buffer);
}

export function pitchFor(id: string): number {
  let hash = 7;
  for (const letter of id) hash = (hash * 31 + letter.charCodeAt(0)) % 997;
  return 110 + (hash % 12) * 14;
}
