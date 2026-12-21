import { BANDS, useEqualizer } from '../../stores/equalizer';

type Chain = { context: AudioContext; input: GainNode; filters: BiquadFilterNode[] };

let chain: Chain | null = null;

function build(): Chain {
  const context = new AudioContext();
  const input = context.createGain();
  let last: AudioNode = input;
  const filters = BANDS.map((frequency, index) => {
    const filter = context.createBiquadFilter();
    filter.type = index === 0 ? 'lowshelf' : index === BANDS.length - 1 ? 'highshelf' : 'peaking';
    filter.frequency.value = frequency;
    last.connect(filter);
    last = filter;
    return filter;
  });
  last.connect(context.destination);
  return { context, input, filters };
}

export function resumeFilters(): void {
  void chain?.context.resume();
}

/**
 * Pasa los elementos de audio por el ecualizador. Mientras esté plano no se crea nada
 * y el sonido sale como siempre.
 */
export function connectFilters(elements: readonly HTMLAudioElement[]): () => void {
  const sources: MediaElementAudioSourceNode[] = [];
  const apply = (gains: number[]) => {
    if (!chain && gains.every((gain) => gain === 0)) return;
    const { context, input, filters } = (chain ??= build());
    if (!sources.length) {
      for (const element of elements) {
        const source = context.createMediaElementSource(element);
        source.connect(input);
        sources.push(source);
      }
    }
    filters.forEach((filter, index) => (filter.gain.value = gains[index] ?? 0));
    // Margen para que subir bandas no sature.
    input.gain.value = 10 ** (-Math.max(0, ...gains) / 40);
    resumeFilters();
  };
  apply(useEqualizer.getState().gains);
  const stop = useEqualizer.subscribe((state) => apply(state.gains));
  return () => {
    stop();
    sources.forEach((source) => source.disconnect());
  };
}
