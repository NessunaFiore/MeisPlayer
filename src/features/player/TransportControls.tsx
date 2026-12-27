import { Heart, Loader, Pause, Play, Repeat, Repeat1, Shuffle, SkipBack, SkipForward } from 'lucide-react';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import { player, queue } from '../../services/ipc/player';
import { favoriteLabel, useFavorites } from '../../services/queries/favorites';
import { usePlayer } from '../../stores/player';
import type { RepeatMode } from '../../types/generated/RepeatMode';
import styles from './TransportControls.module.css';

const NEXT: Record<RepeatMode, RepeatMode> = { off: 'all', all: 'one', one: 'off' };

export function TransportControls() {
  const t = useT();
  const { favorites, onFavorite } = useFavorites();
  const track = usePlayer((s) => s.player.item?.track);
  const favorite = track !== undefined && favorites.includes(track.id);
  const status = usePlayer((s) => s.player.status);
  const shuffle = usePlayer((s) => s.queue.shuffle);
  const repeat = usePlayer((s) => s.queue.repeat);
  const playing = status === 'playing' || status === 'loading';
  const icon = status === 'loading' ? Loader : playing ? Pause : Play;
  return (
    <div className={styles.controls}>
      <IconButton icon={Shuffle} label={t('player.shuffle')} active={shuffle} onClick={() => void queue.setShuffle(!shuffle)} />
      <IconButton icon={SkipBack} label={t('player.previous')} filled onClick={() => void player.previous()} />
      <IconButton icon={icon} label={t(playing ? 'player.pause' : 'player.play')} large spin={status === 'loading'} onClick={() => void player.toggle()} />
      <IconButton icon={SkipForward} label={t('player.next')} filled onClick={() => void player.next()} />
      <IconButton
        icon={repeat === 'one' ? Repeat1 : Repeat}
        label={t(`player.repeat.${repeat}`)}
        active={repeat !== 'off'}
        onClick={() => void queue.setRepeat(NEXT[repeat])}
      />
      <IconButton icon={Heart} label={t(favoriteLabel(favorite))} active={favorite} filled={favorite} disabled={!track} onClick={() => track && onFavorite(track)} />
    </div>
  );
}
