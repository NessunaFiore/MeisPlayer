import { Play, Shuffle } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { Select } from '../../components/ui/Select/Select';
import { useT } from '../../i18n';
import { useUi } from '../../stores/ui';
import styles from '../view.module.css';
import own from './library.module.css';
import { SORTS } from './sort';

type Props = { total?: number; onPlay?: () => void; onShuffle?: () => void };

/** Sin acciones, ocupa su sitio mientras se lee la biblioteca. */
export function SongsBar({ total, onPlay, onShuffle }: Props) {
  const t = useT();
  const { sort, setSort } = useUi();
  return (
    <div className={own.songsBar}>
      <div className={own.toolbar}>
        <Button variant="primary" disabled={!onPlay} onClick={onPlay}>
          <Play size={16} aria-hidden />
          {t('library.playAll')}
        </Button>
        <Button disabled={!onShuffle} onClick={onShuffle}>
          <Shuffle size={16} aria-hidden />
          {t('library.shuffle')}
        </Button>
        {total !== undefined && <span className={styles.muted}>{t('library.count', { count: String(total) })}</span>}
      </div>
      <Select label={t('library.sort')} value={sort} options={SORTS.map((value) => ({ value, label: t(`library.sort.${value}`) }))} onChange={setSort} />
    </div>
  );
}
