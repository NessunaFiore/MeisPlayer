import { useLayoutEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { useT } from '../../i18n';
import styles from './artist.module.css';

/** Dos líneas a la vista; el resto se despliega. Se abre y se cierra pulsando cualquier parte. */
export function Biography({ text }: { text: string }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [long, setLong] = useState(false);
  const paragraph = useRef<HTMLParagraphElement>(null);
  const section = useRef<HTMLElement>(null);
  const toggle = () => {
    // Quien está copiando el texto no quiere que se cierre.
    if (!window.getSelection()?.isCollapsed) return;
    flushSync(() => setOpen(!open));
    // Tras un texto largo, su comienzo puede haber quedado muy arriba.
    if (open) section.current?.scrollIntoView({ block: 'nearest' });
  };
  useLayoutEffect(() => {
    const element = paragraph.current;
    if (!element || open) return;
    const watch = new ResizeObserver(() => setLong(element.scrollHeight > element.clientHeight));
    watch.observe(element);
    return () => watch.disconnect();
  }, [text, open]);
  return (
    <section ref={section} className={styles.bio} data-long={long || open} onClick={long || open ? toggle : undefined}>
      <p ref={paragraph} className={open ? undefined : styles.short}>
        {text}
      </p>
      {(long || open) && (
        <button type="button" className={styles.more} aria-expanded={open}>
          {t(open ? 'artist.less' : 'artist.more')}
        </button>
      )}
    </section>
  );
}
