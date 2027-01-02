import { UNIT } from './Scene';
import { CAMERA } from './shaders';
import { seenFromBehind, tilted, type Mouse, type Pose } from './stance';

/** Pega los textos de la contraportada y la sombra al sitio donde está la caja. */
export function pin(card: HTMLElement, shadow: HTMLElement, box: Pose, mouse: Mouse): void {
  const seen = seenFromBehind(box.turn) && box.shown > 0.02;
  card.style.visibility = seen ? 'visible' : 'hidden';
  if (seen) {
    const { turn, lean } = tilted(box, mouse);
    // El disco en la mano queda por delante.
    card.style.opacity = String(box.shown * (1 - box.held));
    card.style.transform = `translateX(${box.slide}px) perspective(${CAMERA * UNIT}px) translate3d(${box.x * UNIT}px, ${-box.y * UNIT}px, ${box.z * UNIT}px) rotateX(${-lean}rad) rotateY(${turn - Math.PI}rad) scale(${box.size}) translate3d(${-box.spread * UNIT}px, 0, 9px)`;
  }
  shadow.style.opacity = String(box.shown * 0.8);
  shadow.style.transform = `translateX(${box.slide + (box.x + box.spread * box.size * Math.cos(box.turn)) * UNIT}px) scaleX(${Math.max(0.12, Math.abs(Math.cos(box.turn))) * box.size})`;
}
