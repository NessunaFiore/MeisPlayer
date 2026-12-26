import { useState, type FormEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { online } from '../../services/ipc/online';
import { useSession } from '../../services/queries/session';
import { useToasts } from '../../stores/toast';
import styles from './party.module.css';

const NAME = 'meis-party-name';
const PHOTO = 'meis-party-photo';

/** Crear una party online o entrar en la de alguien. */
export function OnlineStart() {
  const t = useT();
  const report = useReport();
  const push = useToasts((s) => s.push);
  const account = useSession().data;
  const [typed, setTyped] = useState(localStorage.getItem(NAME));
  const [photo, setPhoto] = useState(localStorage.getItem(PHOTO) !== 'no');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const name = typed ?? account?.accountName ?? '';

  const start = async (action: Promise<unknown>) => {
    localStorage.setItem(NAME, name);
    localStorage.setItem(PHOTO, photo ? 'yes' : 'no');
    setBusy(true);
    await action;
    setBusy(false);
  };
  const join = (event: FormEvent) => {
    event.preventDefault();
    void start(
      online.join(code, name, photo).catch((error: { code?: string }) => push('error', error.code === 'not_found' ? 'online.badCode' : 'error.network')),
    );
  };
  return (
    <div className={styles.side}>
      <span>{t('online.intro')}</span>
      <label className={styles.field}>
        <span className={styles.muted}>{t('online.name')}</span>
        <Input value={name} maxLength={24} onChange={(event) => setTyped(event.target.value)} />
      </label>
      {account?.connected && <Toggle label={t('online.photo')} checked={photo} onChange={setPhoto} />}
      <Button variant="primary" disabled={busy} onClick={() => void start(report(online.create(name, photo)))}>{t('online.create')}</Button>
      <form className={styles.join} onSubmit={join}>
        <Input value={code} maxLength={9} placeholder={t('online.code')} aria-label={t('online.code')} autoComplete="off" onChange={(event) => setCode(event.target.value.toUpperCase())} />
        <Button type="submit" disabled={busy || code.replace(/[\s-]/g, '').length !== 8}>{t('online.join')}</Button>
      </form>
      <span className={styles.muted}>{t('online.replaces')}</span>
    </div>
  );
}
