import type { MouseEvent } from 'react';
import { Card } from '../../components/ui/Card/Card';
import { toneOf } from '../../hooks/tone';
import { warmOnHover } from '../../hooks/warm';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useMenu } from '../../stores/menu';
import { useUi } from '../../stores/ui';
import type { Entry } from '../../types/generated/Entry';
import type { Track } from '../../types/generated/Track';
import { collectionMenu, playCollection } from '../library/playlistMenu';
import { trackActions } from '../player/trackActions';

/** Una canción suena con el resto de su sección; una colección se abre. */
export function EntryCard({ entry, siblings, photo }: { entry: Entry; siblings: Track[]; photo?: string }) {
  const t = useT();
  const openMenu = useMenu((s) => s.open);
  const { open, navigate, setQuery } = useUi();

  if (entry.type === 'track') {
    const { track } = entry;
    const menu = (event: MouseEvent) => {
      event.preventDefault();
      openMenu(event.clientX, event.clientY, trackActions(track, t));
    };
    const play = () => void queue.replace(siblings, siblings.findIndex((s) => s.id === track.id));
    return (
      <Card
        title={track.title}
        subtitle={track.artists.join(', ')}
        tone={toneOf(track.id)}
        src={track.coverUrl ?? undefined}
        onClick={play}
        onPlay={play}
        onContextMenu={menu}
        {...warmOnHover(track)}
      />
    );
  }

  const { collection } = entry;
  const choose = () => {
    if (collection.kind === 'search') {
      setQuery(collection.title);
      navigate('search');
    } else {
      open(collection);
    }
  };
  return (
    <Card
      title={collection.title}
      subtitle={collection.subtitle}
      tone={toneOf(collection.id)}
      round={collection.kind === 'artist' || collection.kind === 'search'}
      src={collection.coverUrl ?? photo}
      onClick={choose}
      onPlay={collection.kind === 'search' ? undefined : () => playCollection(collection)}
      onContextMenu={(event) => collectionMenu(event, collection, t)}
    />
  );
}
