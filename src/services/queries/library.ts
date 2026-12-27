import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { subscribe } from '../ipc/events';
import { library } from '../ipc/library';
import { useToasts } from '../../stores/toast';

export function useSongs() {
  return useQuery({ queryKey: ['songs'], queryFn: library.songs, staleTime: Infinity });
}

type Progress = { scanned: number; total: number; done: boolean; failed: number };

/** Al terminar de leer una carpeta o una descarga, la biblioteca se vuelve a pedir. */
export function useLibraryEvents() {
  const client = useQueryClient();
  useEffect(() => subscribe('library://playlists', () => void client.invalidateQueries({ queryKey: ['playlists'] })), [client]);
  useEffect(
    () =>
      subscribe<Progress>('library://scan', (next) => {
        if (!next.done) return;
        void client.invalidateQueries({ queryKey: ['songs'] });
        void client.invalidateQueries({ queryKey: ['folders'] });
      }),
    [client],
  );
}

/** Avance del escaneo. */
export function useScanProgress() {
  const [progress, setProgress] = useState<Progress | null>(null);
  const push = useToasts((s) => s.push);
  useEffect(
    () =>
      subscribe<Progress>('library://scan', (next) => {
        setProgress(next.done ? null : next);
        if (next.failed > 0) push('error', 'library.unreadable', { count: String(next.failed) });
      }),
    [push],
  );
  return progress;
}
