import styles from './Skeleton.module.css';

export function Skeleton({ shape, count, label }: { shape: 'card' | 'row'; count: number; label: string }) {
  return (
    <div className={styles[`${shape}s`]} role="status" aria-label={label}>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className={`${styles.block} ${styles[shape]}`} />
      ))}
    </div>
  );
}
