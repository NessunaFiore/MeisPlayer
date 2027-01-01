import { useEffect, useRef, type ReactNode } from 'react';
import styles from './Dialog.module.css';

type Props = { title: string; children: ReactNode; className?: string; onClose?: () => void };

/** Diálogo modal. Sin [onClose] es obligatorio y no se cierra con Escape. */
export function Dialog({ title, children, className = '', onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={`${styles.dialog} ${className}`}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        onClose?.();
      }}
    >
      <h2 className={styles.title}>{title}</h2>
      {children}
    </dialog>
  );
}
