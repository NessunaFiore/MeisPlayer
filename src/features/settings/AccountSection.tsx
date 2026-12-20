import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Select } from '../../components/ui/Select/Select';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { session } from '../../services/ipc/session';
import { useSession } from '../../services/queries/session';
import type { Browser } from '../../types/generated/Browser';
import { AccountAvatar } from '../account/AccountAvatar';
import account from '../account/account.module.css';
import { ProfileList } from '../account/ProfileList';
import styles from '../view.module.css';

const BROWSERS: { value: Browser; label: string }[] = [
  { value: 'firefox', label: 'Firefox' },
  { value: 'edge', label: 'Edge' },
  { value: 'chrome', label: 'Chrome' },
  { value: 'brave', label: 'Brave' },
];

export function AccountSection() {
  const t = useT();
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
      <span className={styles.muted}>{t('account.fallback')}</span>
      <div className={styles.row}>
        <Select label={t('account.browser')} value={browser} options={BROWSERS} onChange={setBrowser} />
        <Button disabled={busy} onClick={() => void act(session.importBrowser(browser))}>
          {t('account.fromBrowser')}
        </Button>
        <Button disabled={busy} onClick={() => void act(session.importFile())}>
          {t('account.fromFile')}
        </Button>
        {status?.legacyAvailable && (
          <Button disabled={busy} onClick={() => void act(session.importV5())}>
            {t('account.fromV5')}
          </Button>
        )}
      </div>
      <span className={styles.notice}>{t('account.terms')}</span>
    </section>
  );
}
