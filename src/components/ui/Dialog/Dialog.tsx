import { useEffect, useRef, type ReactNode } from 'react';
import styles from './Dialog.module.css';

/** Diálogo modal obligatorio: no se cierra con Escape. */
export function Dialog({ title, children }: { title: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog ref={ref} className={styles.dialog} aria-label={title} onCancel={(e) => e.preventDefault()}>
      <h2 className={styles.title}>{title}</h2>
      {children}
    </dialog>
  );
}
