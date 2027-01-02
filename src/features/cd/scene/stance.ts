import model from '../../../assets/cd/jewel-case.json';
import { chain, rotateX, rotateY, scale, translate, type Mat } from './matrix';

/**
 * Dónde está una caja. `turn` la gira entera hacia los lados, `lean` la inclina y `door` abre la tapa.
 * `disc*` mueve el disco dentro de la caja; `held` lo lleva a la mano, con su propio giro.
 * `slide` corre el centro de la escena, en píxeles, y `spread` pone el eje de giro entre la caja y la tapa abierta.
 */
export type Pose = {
  x: number; y: number; z: number; size: number; slide: number; spread: number;
  turn: number; lean: number; door: number;
  discY: number; discZ: number; discTilt: number; discShown: number;
  held: number; discTurn: number; discLean: number;
  shown: number;
};

export const REST: Pose = {
  x: 0, y: 0, z: 0, size: 1, slide: 0, spread: 0, turn: 0, lean: 0, door: 0,
  discY: 0, discZ: 0, discTilt: 0, discShown: 1, held: 0, discTurn: 0, discLean: 0, shown: 1,
};
/** Lo más que se inclina hacia arriba o abajo. */
export const LEAN = 0.42;
/** Dónde queda el disco en la mano, delante de la caja. */
const HAND = { x: 0.1, y: 0, z: 1.5, size: 0.98 };

export type Mouse = { x: number; y: number };
export type Places = { box: Mat; lid: Mat; disc: Mat };

/** El giro sin vueltas de más, entre -π y π. */
export const unwound = (turn: number) => Math.atan2(Math.sin(turn), Math.cos(turn));
export const seenFromBehind = (turn: number) => Math.cos(turn) < 0;
/** El costado que se abre mira hacia quien usa la caja. */
export const edgeInSight = (turn: number) => -Math.sin(turn) > 0.5;

/** El ratón inclina un poco la caja; de espaldas se queda quieta para poder pulsar las canciones. */
export function tilted(box: Pose, mouse: Mouse) {
  const facing = (1 + Math.cos(box.turn)) / 2;
  return { turn: box.turn + mouse.x * 0.07 * facing, lean: box.lean + mouse.y * 0.05 * facing };
}

export function placesOf(box: Pose, mouse: Mouse): Places {
  const { turn, lean } = tilted(box, mouse);
  const [hingeX = 0, hingeZ = 0] = model.hinge;
  const base = chain(translate(box.x, box.y, box.z), rotateX(lean), rotateY(turn), scale(box.size), translate(box.spread, 0, 0));
  const lid = chain(base, translate(hingeX, 0, hingeZ), rotateY(-box.door), translate(-hingeX, 0, -hingeZ));
  const inside = chain(base, translate(0.1, box.discY, -0.018 + box.discZ), rotateX(box.discTilt));
  if (box.held <= 0) return { box: base, lid, disc: inside };
  const way = (from: number, to: number) => from + (to - from) * box.held;
  const disc = chain(
    translate(way(inside[12] ?? 0, HAND.x), way(inside[13] ?? 0, HAND.y), way(inside[14] ?? 0, HAND.z)),
    rotateX(way(lean, box.discLean + mouse.y * 0.08)),
    rotateY(way(turn, box.discTurn + mouse.x * 0.08)),
    scale(way(box.size, HAND.size)),
  );
  return { box: base, lid, disc };
}
