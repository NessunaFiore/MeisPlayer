import { ListMusic, MicVocal, PictureInPicture2, Smartphone, Volume2, VolumeX, X } from 'lucide-react';
import type { MouseEvent } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { Marquee } from '../../components/ui/Marquee/Marquee';
import { Slider } from '../../components/ui/Slider/Slider';
import { toneOf } from '../../hooks/tone';
import { useTint } from '../../hooks/useTint';
import { useT } from '../../i18n';
import { mini } from '../../services/ipc/mini';
import { player, queue } from '../../services/ipc/player';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import { useUi } from '../../stores/ui';
import { DevicesButton } from '../link/DevicesButton';
import { PartyButton } from '../party/PartyButton';
import { Equalizer } from './Equalizer';
import { errorKey } from './errorKey';
import styles from './PlayerBar.module.css';
import { SeekBar } from './SeekBar';
import { trackActions } from './trackActions';
import { FavoriteButton } from './FavoriteButton';
import { TransportControls } from './TransportControls';

/** En Biblioteca va arriba, como en v5; en el resto de pestañas, abajo. */
export function PlayerBar({ top = false }: { top?: boolean }) {
  const t = useT();
  const item = usePlayer((s) => s.player.item);
  const error = usePlayer((s) => (s.player.status === 'error' ? s.player.error : null));
  const away = usePlayer((s) => s.away);
  const volume = usePlayer((s) => (s.player.muted ? 0 : s.player.volume));
  const muted = usePlayer((s) => s.player.muted);
  const { panel, togglePanel, navigate } = useUi();
  const silent = volume === 0;
  const tint = useTint(item?.track.coverUrl, top ? 'top' : 'bar');
  const menu = (event: MouseEvent) => {
    event.preventDefault();
    if (item) useMenu.getState().open(event.clientX, event.clientY, trackActions(item.track, t));
  };
  return (
    <footer className={styles.bar} {...tint}>
      <div className={styles.now} onContextMenu={menu}>
        {item && (
          <>
            <button type="button" className={styles.open} aria-label={t('nav.lyrics')} onClick={() => navigate('lyrics')}>
              <CoverImage key={item.itemId} src={item.track.coverUrl ?? undefined} tone={toneOf(item.track.id)} />
            </button>
            <span className={styles.text}>
              <span className={styles.title}>
                <Marquee text={item.track.title} />
              </span>
              {error ? (
                <span className={styles.error} role="alert">{t(errorKey(error))}</span>
              ) : (
                <span className={styles.artist}>{item.track.artists.join(', ')}</span>
              )}
              {away && (
                <span className={styles.away}>
                  <Smartphone size={12} aria-hidden /> {t('link.playingOn', { name: away.name })}
                </span>
              )}
            </span>
            {!away && <IconButton icon={X} label={t('queue.clear')} onClick={() => void queue.clear()} />}
          </>
        )}
      </div>
      <div className={styles.center}>
        <div className={styles.controls}>
          <Equalizer below={top} />
          <TransportControls>
            <FavoriteButton />
          </TransportControls>
        </div>
        <SeekBar />
      </div>
      <div className={styles.side}>
        <PartyButton below={top} />
        <DevicesButton below={top} />
        <IconButton icon={PictureInPicture2} label={t('mini.open')} onClick={() => void mini.open()} />
        <IconButton icon={MicVocal} label={t('player.lyrics')} active={panel === 'lyrics'} onClick={() => togglePanel('lyrics')} />
        <IconButton icon={ListMusic} label={t('player.queue')} active={panel === 'queue'} onClick={() => togglePanel('queue')} />
        <IconButton icon={silent ? VolumeX : Volume2} label={t('player.volume')} onClick={() => void player.setMuted(!muted)} />
        <div className={styles.volume}>
          <Slider min={0} max={1} step={0.05} value={volume} label={t('player.volume')} onChange={(v) => void player.setVolume(v)} />
        </div>
      </div>
    </footer>
  );
}
