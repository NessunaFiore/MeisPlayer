import type { Stage } from './Stage';

/** Lo que se mueve el ratón antes de contar como arrastre y no como clic. */
const SLACK = 5;
const TURN = 0.0085;
/** Si se suelta tras este rato quieto, la caja no sigue girando. */
const STILL_MS = 90;

type Drag = { x: number; y: number; at: number; moving: boolean; speed: number };

/** Arrastrar gira la caja o el disco, también desde la contraportada; un clic sin arrastrar pulsa. */
export class Handling {
  private drag: Drag | null = null;

  /** `area` reúne la caja y su contraportada; `surface` es la zona de la caja. */
  constructor(private readonly stage: Stage, private readonly area: HTMLElement, private readonly surface: HTMLElement) {
    area.addEventListener('pointerdown', this.down);
    surface.addEventListener('click', this.click);
    surface.addEventListener('keydown', this.key);
    window.addEventListener('pointermove', this.move);
    window.addEventListener('pointerup', this.up);
    window.addEventListener('pointercancel', this.up);
  }

  dispose(): void {
    this.area.removeEventListener('pointerdown', this.down);
    this.surface.removeEventListener('click', this.click);
    this.surface.removeEventListener('keydown', this.key);
    window.removeEventListener('pointermove', this.move);
    window.removeEventListener('pointerup', this.up);
    window.removeEventListener('pointercancel', this.up);
  }

  private down = (event: PointerEvent) => {
    const target = event.target as HTMLElement;
    if (event.button !== 0 || target.closest('input')) return;
    // La barra de desplazamiento queda fuera del ancho útil de la lista.
    if (target !== this.surface && target.clientWidth > 0 && event.offsetX > target.clientWidth) return;
    if (target === this.surface && !this.stage.spot(event.clientX, event.clientY)) return;
    this.drag = { x: event.clientX, y: event.clientY, at: performance.now(), moving: false, speed: 0 };
  };

  private move = (event: PointerEvent) => {
    const { drag, surface } = this;
    if (!drag) {
      const spot = event.target === surface ? this.stage.hover(event.clientX, event.clientY) : this.stage.hover(null);
      surface.style.cursor = spot ? 'pointer' : 'default';
      // Fuera de la caja, arrastrar mueve la ventana.
      surface.toggleAttribute('data-drag', !spot && !this.stage.holding);
      return;
    }
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (!drag.moving) {
      if (Math.hypot(dx, dy) < SLACK) return;
      drag.moving = true;
      this.area.dataset.dragging = '';
      this.stage.grab();
    }
    const now = performance.now();
    this.stage.drag(dx * TURN, dy * TURN * 0.5);
    drag.speed = drag.speed * 0.5 + ((dx * TURN) / Math.max(8, now - drag.at)) * 8;
    Object.assign(drag, { x: event.clientX, y: event.clientY, at: now });
  };

  private up = () => {
    const { drag } = this;
    this.drag = null;
    if (!drag?.moving) return;
    delete this.area.dataset.dragging;
    this.stage.release(performance.now() - drag.at > STILL_MS ? 0 : drag.speed);
    // El clic que llega al soltar no debe pulsar nada.
    const swallow = (event: Event) => event.stopPropagation();
    window.addEventListener('click', swallow, { capture: true, once: true });
    window.setTimeout(() => window.removeEventListener('click', swallow, { capture: true }), 0);
  };

  private click = (event: MouseEvent) => {
    // Con el teclado no hay cursor: cuenta la caja entera.
    if (event.detail === 0) this.stage.press();
    else this.stage.tap(event.clientX, event.clientY);
  };

  private key = (event: KeyboardEvent) => {
    const by = { ArrowLeft: -0.25, ArrowRight: 0.25 }[event.key];
    if (by === undefined) return;
    event.preventDefault();
    this.stage.grab();
    this.stage.drag(by, 0);
  };
}
