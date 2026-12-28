import { useQuery } from '@tanstack/react-query';
import kofi from '../../assets/support/kofi.png';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { getAppInfo } from '../../services/ipc/system';
import { openExternal } from '../../services/ipc/window';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';
import { AndroidBanner } from './AndroidBanner';
import { UpdateSection } from './UpdateSection';

const KOFI_URL = 'https://ko-fi.com/xannystar';

export function AboutView() {
  const t = useT();
  const info = useQuery({ queryKey: ['app-info'], queryFn: getAppInfo, staleTime: Infinity });
  return (
    <div className={styles.view}>
      <ViewHeader title="nav.about" />
      <section className={styles.section}>
        <h2>MeisPlayer</h2>
        {info.data && (
          <div className={styles.muted}>
            <p>{t('about.version', { version: info.data.version })}</p>
            <p>{t('about.system', { os: info.data.os, arch: info.data.arch })}</p>
            {info.data.webview && <p>{t('about.webview', { version: info.data.webview })}</p>}
          </div>
        )}
        <p>{t('about.dedication')}</p>
      </section>
      <section className={styles.section}>
        <h2>{t('support.title')}</h2>
        <p>{t('support.text')}</p>
        <Button variant="primary" onClick={() => void openExternal(KOFI_URL)}>
          <img src={kofi} width={30} height={24} alt="" />
          {t('support.kofi')}
        </Button>
        <p className={styles.muted}>{t('support.contact')}</p>
      </section>
      <UpdateSection />
      <AndroidBanner />
    </div>
  );
}
