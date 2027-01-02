import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useRef, useState } from 'react';
import { localOnly } from '../../app/localOnly';
import { downloads } from '../../services/ipc/downloads';
import { player, queue } from '../../services/ipc/player';
import { useSongs } from '../../services/queries/library';
import { usePlayer } from '../../stores/player';
import { usePlayback } from '../player/usePlayback';
import { startLocal } from './start';

/** Lo común de los temas personalizados: solo suena la biblioteca del equipo. */
export function useLocalMusic() {
  // Antes de la primera carátula.
  useState(localOnly);
  usePlayback();
  const songs = useSongs().data;
  const history = useQuery({ queryKey: ['download-history'], queryFn: downloads.history, staleTime: 60_000 });
  const settled = useRef(false);
  const settling = useRef(false);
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

  // Al entrar, y si llega alguna canción de Explorar: aquí solo suena la biblioteca del equipo.
  const online = queueItems.some((i) => i.track.ref.kind !== 'local') || (item !== null && item.track.ref.kind !== 'local');
  useEffect(() => {
    if (songs === undefined || history.isPending || settling.current || (settled.current && !online)) return;
    settled.current = true;
    settling.current = true;
    void startLocal(list, history.data ?? []).finally(() => {
      settling.current = false;
    });
  }, [songs, list, history.isPending, history.data, online]);

  const toggle = () => void (mine ? player.toggle() : list.length && queue.replace(list, 0));
  const step = (by: number) => void (by > 0 ? player.next() : player.previous());
  return { list, index, current, mine, playing, status, toggle, step };
}
