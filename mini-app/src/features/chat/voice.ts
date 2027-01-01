const LOUD = 5;
/** Enough for speech, and a minute is only about 250 KB. */
const BITS = 32_000;

export interface Mic {
  /** How loud it is right now, from 0 to 1. */
  level: () => number;
  /** Ends the recording and gives the sound. */
  take: () => Promise<Blob>;
  close: () => void;
}

/** Opens the microphone. Fails when the owner does not allow it. */
export async function openMic(): Promise<Mic> {
  // Safari only starts the sound engine inside the tap itself, so it comes first.
  const engine = new AudioContext();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const meter = engine.createAnalyser();
    meter.fftSize = 512;
    engine.createMediaStreamSource(stream).connect(meter);
    const tape = new MediaRecorder(stream, { audioBitsPerSecond: BITS });
    const parts: Blob[] = [];
    tape.addEventListener("dataavailable", (e) => parts.push(e.data));
    tape.start();
    const wave = new Float32Array(meter.fftSize);
    return {
      level() {
        meter.getFloatTimeDomainData(wave);
        const power = wave.reduce((sum, v) => sum + v * v, 0) / wave.length;
        return Math.min(1, Math.sqrt(power) * LOUD);
      },
      take: () =>
        new Promise((done) => {
          const give = () => done(new Blob(parts, { type: tape.mimeType }));
          // A phone call ends the recording by itself. What was said until then counts.
          if (tape.state === "inactive") return give();
          tape.addEventListener("stop", give);
          tape.stop();
        }),
      close() {
        if (tape.state !== "inactive") tape.stop();
        stream.getTracks().forEach((track) => track.stop());
        void engine.close();
      },
    };
  } catch (error) {
    void engine.close();
    throw error;
  }
}
