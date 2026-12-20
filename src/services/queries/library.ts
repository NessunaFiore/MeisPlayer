import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { subscribe } from '../ipc/events';
import { library } from '../ipc/library';

export function useSongs() {
  return useQuery({ queryKey: ['songs'], queryFn: library.songs, staleTime: Infinity });
}

type Progress = { scanned: number; total: number; done: boolean };

/** Avance del escaneo; las canciones se vuelven a pedir conforme llegan. */
export function useScanProgress() {
  const client = useQueryClient();
  const [progress, setProgress] = useState<Progress | null>(null);
  useEffect(
    () =>
      subscribe<Progress>('library://scan', (next) => {
        setProgress(next.done ? null : next);
        if (next.done) void client.invalidateQueries({ queryKey: ['songs'] });
      }),
    [client],
  );
  return progress;
}
