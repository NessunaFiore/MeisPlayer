import type { Mat } from './matrix';
import { CAMERA } from './shaders';
import type { Places } from './stance';

export type Spot = 'disc' | 'lid' | 'back' | 'edge';
type Point = [x: number, y: number, z: number];
type Hit = { spot: Spot; far: number; x: number; y: number };

const WIDE = 1.1;
const TALL = 1;
const DISC = 0.94;

/** Pasa un punto (`w` 1) o una dirección (`w` 0) al sitio propio de una pieza. */
function inside(place: Mat, [x, y, z]: Point, w: 0 | 1): Point {
  const at = (i: number) => place[i] ?? 0;
  const size = at(0) ** 2 + at(1) ** 2 + at(2) ** 2;
  const along = (c: number) => ((x - w * at(12)) * at(c) + (y - w * at(13)) * at(c + 1) + (z - w * at(14)) * at(c + 2)) / size;
  return [along(0), along(4), along(8)];
}

function plane(spot: Spot, place: Mat, depth: number, ray: Point): Hit | null {
  const eye = inside(place, [0, 0, CAMERA], 1);
  const way = inside(place, ray, 0);
  const far = (depth - eye[2]) / way[2];
  if (!Number.isFinite(far) || far < 0) return null;
  return { spot, far, x: eye[0] + way[0] * far, y: eye[1] + way[1] * far };
}

/** Qué pieza queda bajo el cursor. `x`, `y`: distancia al centro, en unidades del modelo. `edge`: si cuenta el costado. */
export function pick(places: Places, x: number, y: number, edge: boolean): Spot | null {
  const ray: Point = [x, y, -CAMERA];
  const inBox = (hit: Hit | null): hit is Hit => hit !== null && Math.abs(hit.x) < WIDE && Math.abs(hit.y) < TALL;
  const disc = plane('disc', places.disc, 0, ray);
  const hits = [plane('lid', places.lid, 0.05, ray), plane('back', places.box, -0.05, ray)].filter(inBox);
  if (disc && Math.hypot(disc.x, disc.y) < DISC) hits.push(disc);
  const first = hits.sort((a, b) => a.far - b.far)[0];
  if (edge && onEdge(places.box, ray, first)) return 'edge';
  return first?.spot ?? null;
}

/** El canto de la caja y la franja de al lado, para que sea fácil acertar. */
function onEdge(place: Mat, ray: Point, first: Hit | undefined): boolean {
  const eye = inside(place, [0, 0, CAMERA], 1);
  const way = inside(place, ray, 0);
  const far = (WIDE - eye[0]) / way[0];
  if (Math.abs(eye[1] + way[1] * far) < TALL && Math.abs(eye[2] + way[2] * far) < 0.1) return true;
  return first !== undefined && first.x > 0.9;
}
