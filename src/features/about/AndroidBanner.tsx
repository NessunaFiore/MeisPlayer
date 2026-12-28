import { useState } from 'react';
import phone from '../../assets/promo/android.webp';
import qr from '../../assets/promo/qr-android.png';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { openExternal } from '../../services/ipc/window';
import styles from './AndroidBanner.module.css';

const WEB_URL = 'https://meisplayer.pages.dev/';

/** El QR se abre por debajo de lo visible: baja hasta mostrarlo entero. */
const reveal = (panel: HTMLElement | null) => {
  panel?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
};

/** Presenta la versión de Android; el QR descarga siempre la última APK publicada. */
export function AndroidBanner() {
  const t = useT();
  const [open, setOpen] = useState(false);
  return (
    <section className={styles.banner}>
      <div className={styles.head}>
        <img className={styles.phone} src={phone} alt="" />
        <div className={styles.text}>
          <h2>{t('promo.title')}</h2>
          <p className={styles.muted}>{t('promo.text')}</p>
        </div>
        <Button aria-expanded={open} onClick={() => setOpen(!open)}>
          {t(open ? 'promo.hide' : 'promo.show')}
        </Button>
        <Button variant="primary" onClick={() => void openExternal(WEB_URL)}>
          {t('promo.web')}
        </Button>
      </div>
      {open && (
        <div ref={reveal} className={styles.scan}>
          <img className={styles.qr} src={qr} alt={t('promo.alt')} />
          <div>
            <h3>{t('promo.scan')}</h3>
            <ol className={styles.steps}>
              <li>{t('promo.step1')}</li>
              <li>{t('promo.step2')}</li>
              <li>{t('promo.step3')}</li>
            </ol>
          </div>
        </div>
      )}
    </section>
  );
}
