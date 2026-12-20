import styles from './Tabs.module.css';

type Props<T extends string> = {
  value: T;
  tabs: { id: T; label: string }[];
  onChange: (value: T) => void;
};

export function Tabs<T extends string>({ value, tabs, onChange }: Props<T>) {
  return (
    <div className={styles.tabs} role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={tab.id === value}
          className={styles.tab}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
