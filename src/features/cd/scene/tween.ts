import type { Pose } from './stance';

type Part = keyof Pose;
/** Última orden de cada parte: la más nueva manda. */
export type Moving = { orders: Partial<Record<Part, number>> };

const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Deja quietas esas partes donde estén. */
export function halt(box: Moving, parts: Part[]): void {
  for (const part of parts) box.orders[part] = (box.orders[part] ?? 0) + 1;
}

/** Lleva cada parte a su sitio en `ms`. `draw` se llama en cada paso. */
export function tween(box: Pose & Moving, goal: Partial<Pose>, ms: number, draw: () => void): Promise<void> {
  const parts = Object.entries(goal).map(([name, to]) => {
    const part = name as Part;
    const order = (box.orders[part] ?? 0) + 1;
    box.orders[part] = order;
    return { part, to, from: box[part], order };
  });
  const length = calm() ? 1 : ms;
  const start = performance.now();
  return new Promise((done) => {
    const step = () => {
      const t = Math.min(1, (performance.now() - start) / length);
      for (const { part, to, from, order } of parts) {
        if (box.orders[part] === order) box[part] = from + (to - from) * ease(t);
      }
      draw();
      if (t < 1) requestAnimationFrame(step);
      else done();
    };
    step();
  });
}
