import { useState, type FormEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { useT } from '../../i18n';
import styles from './library.module.css';

type Props = { label: string; initial?: string; onSave: (name: string) => void };

export function NameForm({ label, initial = '', onSave }: Props) {
  const t = useT();
  const [name, setName] = useState(initial);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    onSave(name);
    setName(initial);
  };
  return (
    <form className={styles.toolbar} onSubmit={submit}>
      <Input value={name} onChange={(e) => setName(e.target.value)} placeholder={t('playlists.name')} aria-label={label} />
      <Button type="submit" disabled={!name.trim()}>
        {label}
      </Button>
    </form>
  );
}
