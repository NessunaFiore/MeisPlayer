import type { LucideIcon } from 'lucide-react';
import type { ButtonHTMLAttributes } from 'react';
import styles from './IconButton.module.css';

type Props = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> & {
  icon: LucideIcon;
  label: string;
  active?: boolean;
  large?: boolean;
  filled?: boolean;
};

export function IconButton({ icon: Icon, label, active, large, filled, ...rest }: Props) {
  const classes = [styles.button, active && styles.active, large && styles.large]
    .filter(Boolean)
    .join(' ');
  return (
    <button type="button" className={classes} aria-label={label} title={label} aria-pressed={active} {...rest}>
      <Icon size={large ? 22 : 18} fill={filled ? 'currentColor' : 'none'} aria-hidden />
    </button>
  );
}
