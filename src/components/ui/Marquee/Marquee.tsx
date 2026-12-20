import { useLayoutEffect, useRef, useState } from 'react';
import styles from './Marquee.module.css';

/** Desliza el texto solo cuando no cabe. */
export function Marquee({ text }: { text: string }) {
  const outer = useRef<HTMLSpanElement>(null);
  const inner = useRef<HTMLSpanElement>(null);
  const [overflow, setOverflow] = useState(0);

  useLayoutEffect(() => {
    const box = outer.current;
    const content = inner.current;
    if (!box || !content) return;
    const measure = () => setOverflow(Math.max(0, content.offsetWidth - box.clientWidth));
    const observer = new ResizeObserver(measure);
    observer.observe(box);
    measure();
    return () => observer.disconnect();
  }, [text]);

  return (
    <span ref={outer} className={styles.outer} title={text}>
      <span
        ref={inner}
        className={overflow ? styles.moving : styles.inner}
        style={{ ['--shift' as string]: `-${overflow}px` }}
      >
        {text}
      </span>
    </span>
  );
}
