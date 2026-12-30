import type { MouseEvent } from 'react';
import { TrackTable } from '../../components/ui/TrackTable/TrackTable';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useFavorites } from '../../services/queries/favorites';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { trackActions } from '../player/trackActions';

/** `top`: las más escuchadas de un artista, numeradas y sin barra de desplazamiento propia. */
export function SongTable({ rows, top, flow }: { rows: Track[]; top?: boolean; flow?: boolean }) {
  const t = useT();
  const openMenu = useMenu((s) => s.open);
  const hearts = useFavorites();
  const activeId = usePlayer((s) => s.player.item?.track.id);
  const menu = (event: MouseEvent, track: Track) => {
    event.preventDefault();
    openMenu(event.clientX, event.clientY, trackActions(track, t));
  };
  return (
    <TrackTable {...hearts} flow={flow ?? top} numbered={top} rows={rows} activeId={activeId} onPlay={(_, index) => void queue.replace(rows, index)} onMenu={menu} />
  );
}
