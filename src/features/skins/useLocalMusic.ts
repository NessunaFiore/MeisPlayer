import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useRef, useState } from 'react';
import { localOnly } from '../../app/localOnly';
import { downloads } from '../../services/ipc/downloads';
import { player, queue } from '../../services/ipc/player';
import { useLibraryEvents, useSongs } from '../../services/queries/library';
import { usePlayer } from '../../stores/player';
import { useToasts } from '../../stores/toast';
import { errorKey } from '../player/errorKey';
import { usePlayback } from '../player/usePlayback';
import { playable, poolOf, startLocal } from './start';
import { useOffline } from './useOffline';

/** Lo común de los temas personalizados: solo suena la biblioteca del equipo y lo guardado en «Sin conexión». */
export function useLocalMusic() {
  // Antes de la primera carátula.
  useState(localOnly);
  usePlayback();
  // La revisión de las carpetas puede terminar con el tema ya abierto.
  useLibraryEvents();
  const notify = useToasts((s) => s.push);
  const songs = useSongs().data;
  const history = useQuery({ queryKey: ['download-history'], queryFn: downloads.history, staleTime: 60_000 });
  const { tracks: offline, isPending: reading } = useOffline();
  const settled = useRef(false);
  const settling = useRef(false);
  const item = usePlayer((s) => s.player.item);
  const status = usePlayer((s) => s.player.status);
  const error = usePlayer((s) => (s.player.status === 'error' ? s.player.error : null));
  const queueItems = usePlayer((s) => s.queue.items);
  const list = useMemo(() => (songs ?? []).filter((s) => s.ref.kind === 'local'), [songs]);
  const pool = useMemo(() => poolOf(item?.track.id, list, offline), [list, offline, item?.track.id]);
  const index = useMemo(() => pool.findIndex((s) => s.id === item?.track.id), [pool, item?.track.id]);
  const current = pool[index];
  const mine = current !== undefined;
  const playing = mine && status === 'playing';

  // Solo esta ventana es transparente; la de cola lleva fondo.
  useEffect(() => {
    document.documentElement.dataset.frameless = '';
  }, []);

  useEffect(() => {
    if (error) notify('error', errorKey(error));
  }, [error, notify]);

  // Al entrar, y si llega alguna canción de Explorar: aquí solo suena lo que está en el equipo.
  const online = useMemo(() => [...queueItems, ...(item ? [item] : [])].some((i) => !playable(i.track, offline)), [queueItems, item, offline]);
  useEffect(() => {
    if (songs === undefined || history.isPending || reading || settling.current || (settled.current && !online)) return;
    // Sin nada que oír, se vuelve a colocar en cuanto lleguen canciones.
    settled.current = list.length > 0 || offline.length > 0;
    settling.current = true;
    void startLocal(list, history.data ?? [], offline).finally(() => {
      settling.current = false;
    });
  }, [songs, list, history.isPending, history.data, online, offline, reading]);

  const toggle = () => {
    if (mine) void player.toggle();
    else if (pool.length > 0) void queue.replace(pool, 0);
    else notify('info', 'skins.noSongs');
  };
  const step = (by: number) => void (by > 0 ? player.next() : player.previous());
  return { list, pool, index, current, mine, playing, status, toggle, step };
}
