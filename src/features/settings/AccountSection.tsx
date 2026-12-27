import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Select } from '../../components/ui/Select/Select';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { session } from '../../services/ipc/session';
import { useSession } from '../../services/queries/session';
import type { Browser } from '../../types/generated/Browser';
import type { Settings } from '../../types/generated/Settings';
import { AccountAvatar } from '../account/AccountAvatar';
import account from '../account/account.module.css';
import { ProfileList } from '../account/ProfileList';
import styles from '../view.module.css';
import { useSaveSettings } from './useSaveSettings';

const BROWSERS: { value: Browser; label: string }[] = [
  { value: 'firefox', label: 'Firefox' },
  { value: 'edge', label: 'Edge' },
  { value: 'chrome', label: 'Chrome' },
  { value: 'brave', label: 'Brave' },
];

export function AccountSection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  const report = useReport();
  const client = useQueryClient();
  const status = useSession().data;
  const [browser, setBrowser] = useState<Browser>('firefox');
  const [busy, setBusy] = useState(false);
  const profiles = useQuery({
    queryKey: ['profiles'],
    queryFn: session.profiles,
    enabled: !!status?.connected && !status.expired,
    retry: 1,
  });
  /** Con la sesión en marcha sobran las otras formas de entrar. */
  const signedOut = !!status && (!status.connected || status.expired);
  const act = async (action: Promise<unknown>) => {
    setBusy(true);
    await report(action);
    await client.invalidateQueries({ queryKey: ['session'] });
    setBusy(false);
  };
  return (
    <section className={styles.section}>
      <h2>{t('settings.account')}</h2>
      <div className={account.identity}>
        <AccountAvatar className={account.large} />
        <span role="status">
          {status?.connected
            ? t('account.connected', { name: status.accountName ?? 'YouTube' })
            : t('account.disconnected')}
        </span>
      </div>
      {status?.connected && (profiles.data?.length ?? 0) > 1 && (
        <>
          <span className={styles.muted}>{t('account.profile')}</span>
          <ProfileList profiles={profiles.data ?? []} current={status.accountName} />
        </>
      )}
      {status?.expired && <span className={styles.danger}>{t('account.expired')}</span>}
      <div className={styles.row}>
        <Button disabled={busy} onClick={() => void act(session.openLogin())}>
          {t(status?.connected ? 'account.renew' : 'account.signIn')}
        </Button>
        {status?.connected && (
          <>
            <Button disabled={busy} onClick={() => void act(session.validate())}>
              {t('account.check')}
            </Button>
            <Button disabled={busy} onClick={() => void act(session.logout())}>
              {t('account.signOut')}
            </Button>
          </>
        )}
      </div>
      {status?.connected && (
        <>
          <Toggle label={t('settings.autoRenew')} checked={settings.autoRenewSession} onChange={(autoRenewSession) => save({ autoRenewSession })} />
          <Toggle label={t('settings.youtubeHistory')} checked={settings.youtubeHistory} onChange={(youtubeHistory) => save({ youtubeHistory })} />
          <span className={styles.muted}>{t('settings.youtubeHistoryHint')}</span>
        </>
      )}
      {signedOut && (
        <>
          <span className={styles.muted}>{t('account.fallback')}</span>
          <div className={styles.row}>
            <Select label={t('account.browser')} value={browser} options={BROWSERS} onChange={setBrowser} />
            <Button disabled={busy} onClick={() => void act(session.importBrowser(browser))}>
              {t('account.fromBrowser')}
            </Button>
            <Button disabled={busy} onClick={() => void act(session.importFile())}>
              {t('account.fromFile')}
            </Button>
          </div>
          <span className={styles.notice}>{t('account.terms')}</span>
        </>
      )}
    </section>
  );
}
