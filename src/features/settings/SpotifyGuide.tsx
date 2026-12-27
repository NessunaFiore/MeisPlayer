import { Copy, ExternalLink } from 'lucide-react';
import step1 from '../../assets/spotify/step1.jpg';
import step2 from '../../assets/spotify/step2.jpg';
import step3 from '../../assets/spotify/step3.jpg';
import step4 from '../../assets/spotify/step4.jpg';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { openExternal } from '../../services/ipc/window';
import { useToasts } from '../../stores/toast';
import styles from '../downloads/Downloads.module.css';

const PANEL = 'https://developer.spotify.com/dashboard';
const REDIRECT = 'http://127.0.0.1:8080/callback';

/** Cómo crear la app en Spotify y qué copiar de ella. */
export function SpotifyGuide() {
  const t = useT();
  const push = useToasts((s) => s.push);
  const copy = () => void navigator.clipboard.writeText(REDIRECT).then(() => push('info', 'spotify.copied'));
  return (
    <details open>
      <summary>{t('spotify.how')}</summary>
      <ol className={styles.steps}>
        <li>
          <p>{t('spotify.step1')}</p>
          <Button onClick={() => void openExternal(PANEL)}>
            <ExternalLink size={16} aria-hidden />
            {t('spotify.openPanel')}
          </Button>
          <img src={step1} alt="" loading="lazy" />
        </li>
        <li>
          <p>{t('spotify.step2')}</p>
          <Button onClick={copy}>
            <Copy size={16} aria-hidden />
            {REDIRECT}
          </Button>
          <img src={step2} alt="" loading="lazy" />
        </li>
        <li>
          <p>{t('spotify.step3')}</p>
        </li>
        <li>
          <p>{t('spotify.step4')}</p>
          <img src={step3} alt="" loading="lazy" />
        </li>
        <li>
          <p>{t('spotify.step5')}</p>
          <img src={step4} alt="" loading="lazy" />
        </li>
      </ol>
    </details>
  );
}
