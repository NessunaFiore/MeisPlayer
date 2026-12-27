import { listen, type UnlistenFn } from '@tauri-apps/api/event';
import { call } from '../../services/ipc/invoke';
import { connectFilters, resumeFilters } from './audioFilters';
import type { PlayerStatus } from '../../types/generated/PlayerStatus';

type Load = { generation: number; url: string; startMs: number; autoplay: boolean };
type Control = { action: 'play' | 'pause' | 'seek' | 'volume' | 'stop'; value: number | null };

const REPORT_EVERY_MS = 250;

/** Salida de audio: dos elementos para que la siguiente entre casi sin hueco. */
export class AudioEngine {
  private readonly elements = [new Audio(), new Audio()] as const;
  private current: 0 | 1 = 0;
  private generation = 0;
  private reportedAt = 0;
  private unlisten: UnlistenFn[] = [];
  private disposed = false;
  private disconnect: () => void = () => {};

  constructor() {
    for (const element of this.elements) {
      // Sin esto el ecualizador recibiría silencio del proxy local.
      element.crossOrigin = 'anonymous';
      this.watch(element);
    }
    this.disconnect = connectFilters(this.elements);
  }

  private get active(): HTMLAudioElement {
    return this.elements[this.current];
  }

  private get standby(): HTMLAudioElement {
    return this.elements[this.current === 0 ? 1 : 0];
  }

  async connect(): Promise<void> {
    this.unlisten = await Promise.all([
      listen<Load>('audio://load', (e) => this.load(e.payload)),
      listen<{ url: string }>('audio://preload', (e) => this.preload(e.payload.url)),
      listen<Control>('audio://control', (e) => this.control(e.payload)),
    ]);
    if (this.disposed) this.dispose();
    else await call('audio_ready');
  }

  dispose(): void {
    this.disposed = true;
    this.disconnect();
    this.unlisten.forEach((stop) => stop());
    this.unlisten = [];
    this.elements.forEach((element) => this.release(element));
  }

  private release(element: HTMLAudioElement): void {
    element.pause();
    element.removeAttribute('src');
    element.load();
  }

  private load({ generation, url, startMs, autoplay }: Load): void {
    this.generation = generation;
    const preloaded = this.standby.getAttribute('src') === url && !this.standby.error;
    if (preloaded) {
      const previous = this.active;
      this.current = this.current === 0 ? 1 : 0;
      this.release(previous);
    } else {
      this.release(this.standby);
      this.active.src = url;
    }
    const element = this.active;
    element.currentTime = startMs / 1000;
    if (autoplay) this.start(element);
    // Ya estaba preparada: no volverá a avisar de su duración.
    else if (preloaded && element.readyState > 0) this.report('paused');
  }

  private preload(url: string): void {
    if (this.active.getAttribute('src') === url) return;
    this.standby.preload = 'auto';
    this.standby.src = url;
  }

  private start(element: HTMLAudioElement): void {
    resumeFilters();
    element.play().catch((error: unknown) => {
      // Cambiar de pista interrumpe la promesa anterior; los fallos reales llegan por "error".
      if (!(error instanceof DOMException)) console.error(error);
    });
  }

  private control({ action, value }: Control): void {
    if (action === 'play') this.start(this.active);
    else if (action === 'pause') this.active.pause();
    else if (action === 'stop') this.elements.forEach((element) => this.release(element));
    else if (action === 'seek') this.active.currentTime = (value ?? 0) / 1000;
    else this.elements.forEach((element) => (element.volume = value ?? 1));
  }

  private report(status: PlayerStatus): void {
    const { currentTime, duration } = this.active;
    this.reportedAt = performance.now();
    void call('audio_report', {
      generation: this.generation,
      status,
      positionMs: Math.round(currentTime * 1000),
      durationMs: Number.isFinite(duration) ? Math.round(duration * 1000) : null,
    });
  }

  private watch(element: HTMLAudioElement): void {
    const on = (name: string, handler: () => void) =>
      element.addEventListener(name, () => {
        if (element === this.active && element.hasAttribute('src')) handler();
      });
    // En pausa también se sabe ya cuánto dura.
    on('loadedmetadata', () => this.report(element.paused ? 'paused' : 'loading'));
    on('playing', () => this.report('playing'));
    on('waiting', () => this.report('loading'));
    on('seeked', () => this.report(element.paused ? 'paused' : 'playing'));
    on('pause', () => {
      if (element.readyState > 0 && !element.ended) this.report('paused');
    });
    on('timeupdate', () => {
      if (!element.paused && performance.now() - this.reportedAt >= REPORT_EVERY_MS) this.report('playing');
    });
    on('ended', () => void call('audio_ended', { generation: this.generation }));
    on('error', () => void call('audio_failed', { generation: this.generation }));
  }
}
