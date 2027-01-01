import { Ellipsis, Maximize2, MicVocal, X } from 'lucide-react';
import { useEffect, useState, type MouseEvent } from 'react';
import { ContextMenu } from '../../components/ui/ContextMenu/ContextMenu';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { Marquee } from '../../components/ui/Marquee/Marquee';
import { toneOf } from '../../hooks/tone';
import { useTint } from '../../hooks/useTint';
import { useT } from '../../i18n';
import { mini } from '../../services/ipc/mini';
import { player } from '../../services/ipc/player';
import { connectPlayer, usePlayer } from '../../stores/player';
import { useMenu } from '../../stores/menu';
import { FavoriteButton } from '../player/FavoriteButton';
import { SeekBar } from '../player/SeekBar';
import { trackActions } from '../player/trackActions';
import { TransportControls } from '../player/TransportControls';
import { QueuePanel } from '../queue/QueuePanel';
import { MiniLyrics } from './MiniLyrics';
import styles from './MiniPlayer.module.css';
import { VolumeControl } from './VolumeControl';

/** Solo refleja y manda órdenes: el audio sigue en la ventana principal. */
export function MiniApp() {
  const t = useT();
  const item = usePlayer((s) => s.player.item);
  const playing = usePlayer((s) => s.player.status === 'playing' || s.player.status === 'loading');
  const openMenu = useMenu((s) => s.open);
  const [lyrics, setLyrics] = useState(false);
  const tint = useTint(item?.track.coverUrl, 'top');

  useEffect(() => {
    document.documentElement.dataset.frameless = '';
    return connectPlayer();
  }, []);

  const menu = (event: MouseEvent) => {
    event.preventDefault();
    if (item) openMenu(event.clientX, event.clientY, trackActions(item.track, t));
  };

  return (
    <div className={styles.mini} onContextMenu={menu} {...tint}>
      <header className={styles.bar} data-tauri-drag-region>
        <IconButton icon={MicVocal} label={t('player.lyrics')} active={lyrics} onClick={() => setLyrics(!lyrics)} />
        <VolumeControl />
        <FavoriteButton />
        <IconButton
          icon={Ellipsis}
          label={t('mini.more')}
          disabled={!item}
          onClick={menu}
        />
        <span className={styles.space} data-tauri-drag-region />
        <IconButton icon={Maximize2} label={t('mini.restore')} onClick={() => void mini.close()} />
        <IconButton icon={X} label={t('mini.close')} onClick={() => void (playing ? player.toggle().then(mini.close) : mini.close())} />
      </header>
      {/* En modo letra solo se ve la letra, hasta volver a cambiar de modo. */}
      {lyrics ? (
        <MiniLyrics track={item?.track} />
      ) : (
        <>
        <div className={styles.now} data-tauri-drag-region>
          {item && <CoverImage key={item.itemId} src={item.track.coverUrl ?? undefined} tone={toneOf(item.track.id)} className={styles.cover} />}
          <span className={styles.text}>
            <span className={styles.title}>
              <Marquee text={item?.track.title ?? t('lyrics.nothing')} />
            </span>
            <span className={styles.artist}>{item?.track.artists.join(', ')}</span>
          </span>
        </div>
        <SeekBar />
        <div className={styles.queueWrap}>
          <QueuePanel />
        </div>
        <footer className={styles.controls}>
          <TransportControls />
        </footer>
        </>
      )}
      <ContextMenu />
    </div>
  );
}
