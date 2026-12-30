import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useRef } from 'react';
import { Toaster } from '../../components/ui/Toast/Toaster';
import { downloads } from '../../services/ipc/downloads';
import { player, queue } from '../../services/ipc/player';
import { resizeWindow } from '../../services/ipc/window';
import { useSongs } from '../../services/queries/library';
import { usePlayer } from '../../stores/player';
import { usePlayback } from '../player/usePlayback';
import { Catalog } from './Catalog';
import { DeckControls } from './DeckControls';
import { DeckKnobs } from './DeckKnobs';
import deck from './deck.module.css';
import { latestLocalIndex } from './latestLocal';
import { CATALOG_WIDTH, INSERT_HEIGHT, STAGE_PX } from './layout';
import { Record } from './Record';
import { usePanel } from './usePanel';
import { useVinylSounds } from './useVinylSounds';

/** La app entera como tocadiscos. Solo reproduce la biblioteca local. */
export function VinylApp() {
  usePlayback();
  const songs = useSongs().data;
  const history = useQuery({ queryKey: ['download-history'], queryFn: downloads.history, staleTime: 60_000 });
  const discs = usePanel(1200);
  const sheet = usePanel(480);
  const shelf = discs.mounted || sheet.mounted;
  const height = discs.mounted && sheet.mounted ? INSERT_HEIGHT : STAGE_PX.height;
  const targetWidth = STAGE_PX.width + (shelf ? CATALOG_WIDTH : 0);
  const appliedSize = useRef({ width: STAGE_PX.width, height: STAGE_PX.height });
  const positioned = useRef(false);
  const state = usePlayer((s) => s.player);
  const queueItems = usePlayer((s) => s.queue.items);
  const list = useMemo(() => (songs ?? []).filter((s) => s.ref.kind === 'local'), [songs]);
  const index = useMemo(() => list.findIndex((s) => s.id === state.item?.track.id), [list, state.item?.track.id]);
  const current = list[index];
  const mine = current !== undefined && current.ref.kind === 'local';
  const playing = mine && state.status === 'playing';
  useVinylSounds(state.status, mine);

  // Solo esta ventana es transparente; la de cola lleva fondo.
  useEffect(() => {
    document.documentElement.dataset.frameless = '';
  }, []);

  // Al entrar en Vinilo, se posiciona en la última canción descargada de la biblioteca local.
  useEffect(() => {
    if (positioned.current || songs === undefined || history.isPending) return;
    positioned.current = true;
    if (list.length === 0) return;
    void queue.load(list, latestLocalIndex(list, history.data ?? []));
  }, [songs, list, history.isPending, history.data]);

  // Vinilo nunca reproduce pistas de Explorar: si entra alguna no local, se reemplaza por biblioteca local.
  useEffect(() => {
    if (!positioned.current) return;
    const hasRemote = queueItems.some((item) => item.track.ref.kind !== 'local') || (state.item !== null && state.item.track.ref.kind !== 'local');
    if (!hasRemote) return;
    const localQueue = queueItems.filter((item) => item.track.ref.kind === 'local').map((item) => item.track);
    if (localQueue.length > 0) {
      void queue.load(localQueue, 0);
    } else if (list.length > 0) {
      void queue.load(list, latestLocalIndex(list, history.data ?? []));
    } else {
      void queue.clear();
    }
  }, [queueItems, state.item, list, history.data]);

  useEffect(() => {
    const prev = appliedSize.current;
    if (prev.width === targetWidth && prev.height === height) return;
    const shrinking = targetWidth < prev.width || height < prev.height;
    const apply = () => {
      appliedSize.current = { width: targetWidth, height };
      void resizeWindow(targetWidth, height);
    };
    if (!shrinking) {
      apply();
      return;
    }
    // Espera a que termine la animación de cierre antes de encoger el swapchain transparente de WebView2.
    const timer = window.setTimeout(apply, 500);
    return () => window.clearTimeout(timer);
  }, [targetWidth, height]);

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
