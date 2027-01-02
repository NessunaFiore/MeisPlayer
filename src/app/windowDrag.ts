import { dragWindow } from '../services/ipc/window';

/** Lo que se mueve el ratón antes de contar como arrastre y no como clic. */
const SLACK = 3;

/** Las zonas con `data-drag` mueven la ventana. Solo cuenta la propia zona, no lo que tenga dentro. */
export function dragByZones() {
  let from: { x: number; y: number } | null = null;
  window.addEventListener('mousedown', (event) => {
    const zone = event.button === 0 && event.target instanceof Element && event.target.hasAttribute('data-drag');
    from = zone ? { x: event.clientX, y: event.clientY } : null;
    // Sin esto empezaría a seleccionar texto.
    if (zone) event.preventDefault();
  });
  window.addEventListener('mousemove', (event) => {
    if (!from) return;
    if (!(event.buttons & 1)) from = null;
    else if (Math.hypot(event.clientX - from.x, event.clientY - from.y) >= SLACK) {
      from = null;
      void dragWindow();
    }
  });
}
