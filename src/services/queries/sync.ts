import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { subscribe } from '../ipc/events';
import { sync } from '../ipc/sync';

export function useSyncStatus() {
  return useQuery({ queryKey: ['sync', 'status'], queryFn: sync.status });
}

export function useResumeOffer() {
  return useQuery({ queryKey: ['sync', 'offer'], queryFn: sync.offer });
}

export function useSyncConflicts() {
  return useQuery({ queryKey: ['sync', 'conflicts'], queryFn: sync.conflicts });
}

/** Mounted once: refreshes what a sync round may have changed. */
export function useSyncEvents() {
  const client = useQueryClient();
  useEffect(
    () =>
      subscribe<boolean>('sync://changed', (changed) => {
        void client.invalidateQueries({ queryKey: ['sync'] });
        if (changed) {
          void client.invalidateQueries({ queryKey: ['playlists'] });
          void client.invalidateQueries({ queryKey: ['explore'] });
        }
      }),
    [client],
  );
}
