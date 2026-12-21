/** Efectos sintetizados: no hay archivos de audio que distribuir. */

let context: AudioContext | undefined;

function play(seconds: number, shape: (time: number) => number) {
  context ??= new AudioContext();
  const buffer = context.createBuffer(1, Math.ceil(context.sampleRate * seconds), context.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < data.length; i += 1) data[i] = shape(i / context.sampleRate);
  const source = context.createBufferSource();
  source.buffer = buffer;
  source.connect(context.destination);
  void context.resume();
  source.start();
}

const noise = () => Math.random() * 2 - 1;
const click = () => (Math.random() > 0.9985 ? noise() * 0.5 : 0);

/** Golpe grave de la aguja y un crepitar que se apaga. */
export const needleDrop = () =>
  play(0.9, (t) => {
    const thump = Math.sin(2 * Math.PI * 70 * t) * Math.exp(-t * 18) * 0.35;
    return thump + (noise() * 0.015 + click() * 0.6) * Math.exp(-t * 3);
  });

/** La aguja se levanta: un roce corto que baja de tono. */
export const needleLift = () =>
  play(0.35, (t) => {
    const slide = Math.sin(2 * Math.PI * (420 * t - 500 * t * t)) * 0.06;
    return (slide + noise() * 0.03) * Math.exp(-t * 9);
  });

/** Interruptor mecánico: dos golpes secos, el de bajar y el del tope. */
export const switchClick = () =>
  play(0.12, (t) => {
    const hit = (at: number, level: number) =>
      t < at ? 0 : (noise() * 0.5 + Math.sin(2 * Math.PI * 1800 * (t - at))) * Math.exp(-(t - at) * 260) * level;
    const body = Math.sin(2 * Math.PI * 160 * t) * Math.exp(-t * 60) * 0.25;
    return hit(0, 0.3) + hit(0.045, 0.18) + body;
  });
