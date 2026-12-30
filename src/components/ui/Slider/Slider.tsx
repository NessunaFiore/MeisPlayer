import { useRef, useState, type KeyboardEvent, type PointerEvent, type WheelEvent } from 'react';
import { keyValue, snap, valueAt, type Range } from './math';
import styles from './Slider.module.css';

type Props = Range & {
  value: number;
  label: string;
  onChange: (value: number) => void;
  formatValue?: (value: number) => string;
  /** Punto en la posición actual, para que se vea que se arrastra. */
  thumb?: boolean;
};

/** Clic, arrastre, rueda y teclado. Durante el arrastre solo confirma al soltar. */
export function Slider({ value, label, onChange, formatValue, thumb = false, ...range }: Props) {
  const track = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<number | null>(null);
  const shown = drag ?? value;
  const ratio = range.max > range.min ? (shown - range.min) / (range.max - range.min) : 0;

  const at = (clientX: number) => {
    const box = track.current?.getBoundingClientRect();
    return box ? valueAt(clientX, box.left, box.width, range) : value;
  };
  const down = (event: PointerEvent<HTMLDivElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    setDrag(at(event.clientX));
  };
  const move = (event: PointerEvent) => {
    if (drag !== null) setDrag(at(event.clientX));
  };
  const up = (event: PointerEvent) => {
    if (drag === null) return;
    onChange(at(event.clientX));
    setDrag(null);
  };
  const wheel = (event: WheelEvent) => onChange(snap(value - Math.sign(event.deltaY) * range.step, range));
  const key = (event: KeyboardEvent) => {
    const next = keyValue(event.key, value, range);
    if (next === null) return;
    event.preventDefault();
    onChange(next);
  };

  return (
    <div
      className={styles.slider}
      role="slider"
      tabIndex={0}
      aria-label={label}
      aria-valuemin={range.min}
      aria-valuemax={range.max}
      aria-valuenow={shown}
      aria-valuetext={formatValue?.(shown)}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={() => setDrag(null)}
      onWheel={wheel}
      onKeyDown={key}
    >
      <div ref={track} className={styles.track}>
        <div className={styles.fill} style={{ transform: `scaleX(${ratio})` }} />
      </div>
      {thumb && <span className={styles.thumb} style={{ left: `${ratio * 100}%` }} />}
    </div>
  );
}
