import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useRef, useState } from 'react';
import { localOnly } from '../../app/localOnly';
import { downloads } from '../../services/ipc/downloads';
import { player, queue } from '../../services/ipc/player';
import { useSongs } from '../../services/queries/library';
import { usePlayer } from '../../stores/player';
import { usePlayback } from '../player/usePlayback';
import { latestLocalIndex } from './latestLocal';

/** Lo común de los temas personalizados: solo suena la biblioteca del equipo. */
export function useLocalMusic() {
  // Antes de la primera carátula.
  useState(localOnly);
  usePlayback();
  const songs = useSongs().data;
  const history = useQuery({ queryKey: ['download-history'], queryFn: downloads.history, staleTime: 60_000 });
  const positioned = useRef(false);
  const item = usePlayer((s) => s.player.item);
  const status = usePlayer((s) => s.player.status);
  const queueItems = usePlayer((s) => s.queue.items);
  const list = useMemo(() => (songs ?? []).filter((s) => s.ref.kind === 'local'), [songs]);
  const index = useMemo(() => list.findIndex((s) => s.id === item?.track.id), [list, item?.track.id]);
  const current = list[index];
  const mine = current !== undefined;
  const playing = mine && status === 'playing';

  // Solo esta ventana es transparente; la de cola lleva fondo.
  useEffect(() => {
    document.documentElement.dataset.frameless = '';
  }, []);

  // Al entrar se posiciona en la última canción descargada de la biblioteca local.
  useEffect(() => {
    if (positioned.current || songs === undefined || history.isPending) return;
    positioned.current = true;
    if (list.length === 0) return;
    void queue.load(list, latestLocalIndex(list, history.data ?? []));
  }, [songs, list, history.isPending, history.data]);

  // Nunca se reproducen pistas de Explorar: si entra alguna no local, se reemplaza por biblioteca local.
  useEffect(() => {
    if (!positioned.current) return;
    const hasRemote = queueItems.some((i) => i.track.ref.kind !== 'local') || (item !== null && item.track.ref.kind !== 'local');
    if (!hasRemote) return;
    const localQueue = queueItems.filter((i) => i.track.ref.kind === 'local').map((i) => i.track);
    if (localQueue.length > 0) {
      void queue.load(localQueue, 0);
    } else if (list.length > 0) {
      void queue.load(list, latestLocalIndex(list, history.data ?? []));
    } else {
      void queue.clear();
    }
  }, [queueItems, item, list, history.data]);

  const toggle = () => void (mine ? player.toggle() : list.length && queue.replace(list, 0));
  const step = (by: number) => void (by > 0 ? player.next() : player.previous());
  return { list, index, current, mine, playing, status, toggle, step };
}
