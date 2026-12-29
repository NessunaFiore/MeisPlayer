import { ArrowLeft, Play } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import styles from './artist.module.css';

type Props = { name: string; photo?: string; banner?: string; onBack: () => void; loading: boolean; onPlay?: () => void };

/** Portada, foto y nombre. Sin portada propia, el fondo es su foto difuminada. */
export function ArtistHero({ name, photo, banner, onBack, loading, onPlay }: Props) {
  const t = useT();
  const back = banner ?? photo;
  return (
    <header className={styles.hero}>
      {back && <img key={back} className={banner ? styles.banner : styles.blurred} src={back} alt="" decoding="async" referrerPolicy="no-referrer" />}
      <Button className={styles.back} onClick={onBack}>
        <ArrowLeft size={16} aria-hidden />
        {t('explore.back')}
      </Button>
      <div className={styles.who}>
        <CoverImage src={photo} tone={toneOf(name)} round className={styles.photo} />
        <h1 className={styles.name}>{name}</h1>
        {/* Mientras carga ya ocupa su sitio, para que el nombre no se mueva. */}
        {(onPlay || loading) && (
          <Button variant="primary" disabled={!onPlay} onClick={onPlay}>
            <Play size={16} aria-hidden />
            {t('explore.playAll')}
          </Button>
        )}
      </div>
    </header>
  );
}
