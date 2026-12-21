import { useRef, type KeyboardEvent, type PointerEvent, type WheelEvent } from 'react';
import styles from './deck.module.css';
import { place } from './layout';

/** Píxeles de arrastre que recorren la perilla de un extremo al otro. */
const DRAG = 150;
const STEP = 0.05;
const SIZE = 40;

type Props = {
  image: string;
  center: [number, number];
  /** Posición entre 0 y 1. */
  value: number;
  label: string;
  text: string;
  onChange: (value: number) => void;
};

/** Perilla recortada del tocadiscos: se gira arrastrando, con la rueda o las flechas. */
export function Knob({ image, center: [x, y], value, label, text, onChange }: Props) {
  const from = useRef<{ x: number; value: number } | null>(null);
  const turn = (next: number) => onChange(Math.min(1, Math.max(0, next)));
  const down = (event: PointerEvent<HTMLButtonElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    from.current = { x: event.clientX, value };
  };
  const move = (event: PointerEvent) => {
    if (from.current) turn(from.current.value + (event.clientX - from.current.x) / DRAG);
  };
  const release = () => (from.current = null);
  const wheel = (event: WheelEvent) => turn(value - Math.sign(event.deltaY) * STEP);
  const keys = (event: KeyboardEvent) => {
    const step = ['ArrowUp', 'ArrowRight'].includes(event.key) ? STEP : ['ArrowDown', 'ArrowLeft'].includes(event.key) ? -STEP : 0;
    if (!step) return;
    event.preventDefault();
    turn(value + step);
  };
  return (
    <button
      type="button"
      role="slider"
      className={styles.knob}
      style={place(x - SIZE / 2, y - SIZE / 2, SIZE, SIZE)}
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(value * 100)}
      aria-valuetext={text}
      title={`${label} ${text}`}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={release}
      onPointerCancel={release}
      onWheel={wheel}
      onKeyDown={keys}
    >
      <span style={{ transform: `rotate(${value * 270 - 135}deg)` }}>
        <img src={image} alt="" draggable={false} />
      </span>
    </button>
  );
}
