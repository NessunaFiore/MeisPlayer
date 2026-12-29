import { useEffect, useMemo } from 'react';
import { Toaster } from '../../components/ui/Toast/Toaster';
import { player, queue } from '../../services/ipc/player';
import { resizeWindow } from '../../services/ipc/window';
import { useSongs } from '../../services/queries/library';
import { usePlayer } from '../../stores/player';
import { usePlayback } from '../player/usePlayback';
import { Catalog } from './Catalog';
import { DeckControls } from './DeckControls';
import { DeckKnobs } from './DeckKnobs';
import deck from './deck.module.css';
import { CATALOG_WIDTH, INSERT_HEIGHT, STAGE_PX } from './layout';
import { Record } from './Record';
import { usePanel } from './usePanel';
import { useVinylSounds } from './useVinylSounds';

/** La app entera como tocadiscos. Solo reproduce la biblioteca local. */
export function VinylApp() {
  usePlayback();
  const songs = useSongs().data;
  const discs = usePanel();
  const sheet = usePanel();
  const shelf = discs.mounted || sheet.mounted;
  const height = discs.mounted && sheet.mounted ? INSERT_HEIGHT : STAGE_PX.height;
  const state = usePlayer((s) => s.player);
  const list = useMemo(() => songs ?? [], [songs]);
  const index = useMemo(() => list.findIndex((s) => s.id === state.item?.track.id), [list, state.item?.track.id]);
  const current = list[index];
  const mine = current !== undefined;
  const playing = mine && state.status === 'playing';
  useVinylSounds(state.status, mine);

  // Solo esta ventana es transparente; la de cola lleva fondo.
  useEffect(() => {
    document.documentElement.dataset.frameless = '';
  }, []);

  useEffect(() => {
    void resizeWindow(STAGE_PX.width + (shelf ? CATALOG_WIDTH : 0), height);
  }, [shelf, height]);

  return (
    <div className={deck.app} style={{ height }}>
      <main className={deck.stage} style={STAGE_PX}>
        <Record index={Math.max(index, 0)} cover={current?.coverUrl ?? null} title={current?.title ?? ''} artist={current?.artists.join(', ') ?? ''} playing={playing} />
        <DeckControls
          discs={discs.open}
          onDiscs={discs.toggle}
          songs={sheet.open}
          onSongs={sheet.toggle}
          playing={playing}
          mine={mine}
          onToggle={() => void (mine ? player.toggle() : list.length && queue.replace(list, 0))}
          onStep={(step) => void (step > 0 ? player.next() : player.previous())}
        />
        <DeckKnobs />
      </main>
      {shelf && <Catalog songs={list} current={current} discs={discs} sheet={sheet} />}
      <Toaster />
    </div>
  );
}
