import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { toneOf } from '../../hooks/tone';
import { useTint } from '../../hooks/useTint';
import { useT } from '../../i18n';
import { usePlayer } from '../../stores/player';
import { LyricsPanel } from './LyricsPanel';
import styles from './LyricsView.module.css';

/** Vista propia de la letra, como en v5: la portada en grande y la letra debajo. */
export function LyricsView() {
  const t = useT();
  const track = usePlayer((s) => s.player.item?.track);
  const tint = useTint(track?.coverUrl, 'panel');
  if (!track) return <EmptyState text={t('lyrics.nothing')} />;
  return (
    <div className={styles.view} {...tint}>
      <header className={styles.hero}>
        <CoverImage key={track.id} src={track.coverUrl?.replace(/=w\d+-h\d+/, '=w640-h640')} tone={toneOf(track.id)} className={styles.cover} />
        <h1>{track.title}</h1>
        <p>{[track.artists.join(', '), track.album].filter(Boolean).join(' · ')}</p>
      </header>
      <LyricsPanel bare />
    </div>
  );
}
