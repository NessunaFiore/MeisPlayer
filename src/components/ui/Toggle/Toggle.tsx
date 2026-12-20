import styles from './Toggle.module.css';

type Props = { label: string; checked: boolean; onChange: (checked: boolean) => void };

export function Toggle({ label, checked, onChange }: Props) {
  return (
    <button type="button" role="switch" aria-checked={checked} className={styles.toggle} onClick={() => onChange(!checked)}>
      <span className={styles.track}>
        <span className={styles.knob} />
      </span>
      {label}
    </button>
  );
}
