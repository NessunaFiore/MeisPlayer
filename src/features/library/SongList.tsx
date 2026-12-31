import type { MouseEvent, ReactNode } from 'react';
import { TrackTable } from '../../components/ui/TrackTable/TrackTable';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useFavorites } from '../../services/queries/favorites';
import { useMenu, type MenuEntry } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { trackActions } from '../player/trackActions';

type Props = { tracks: Track[]; extra?: (track: Track, index: number) => MenuEntry[]; numbered?: boolean; header?: ReactNode };

/** Tabla virtualizada: reproducir toca la lista entera desde la canción elegida. */
export function SongList({ tracks, extra, numbered, header }: Props) {
  const t = useT();
  const openMenu = useMenu((s) => s.open);
  const hearts = useFavorites();
  const activeId = usePlayer((s) => s.player.item?.track.id);
  const menu = (event: MouseEvent, track: Track) => {
    event.preventDefault();
    const index = tracks.indexOf(track);
    openMenu(event.clientX, event.clientY, [...trackActions(track, t), ...(extra?.(track, index) ?? [])]);
  };
  return (
    <TrackTable {...hearts} numbered={numbered} header={header} rows={tracks} activeId={activeId} onPlay={(_, index) => void queue.replace(tracks, index)} onMenu={menu} />
  );
}
