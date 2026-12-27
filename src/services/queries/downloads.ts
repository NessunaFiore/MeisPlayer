import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import type { Job } from '../../types/generated/Job';
import { downloads, spotify, type Batch } from '../ipc/downloads';
import { subscribe } from '../ipc/events';
import { spotifyImport } from '../ipc/spotifyImport';

const KEY = ['downloads', 'batch'];

/** La lista se mantiene al día con los avisos del backend. */
export function useBatch() {
  const client = useQueryClient();
  useEffect(() => {
    const offBatch = subscribe<Batch>('download://batch', (batch) => {
      client.setQueryData(KEY, batch);
      void client.invalidateQueries({ queryKey: ['downloads', 'history'] });
    });
    const offJob = subscribe<Job>('download://job', (job) => {
      client.setQueryData<Batch>(KEY, (batch) =>
        batch ? { ...batch, jobs: batch.jobs.map((old) => (old.id === job.id ? job : old)) } : batch,
      );
    });
    return () => {
      offBatch();
      offJob();
    };
  }, [client]);
  return useQuery({ queryKey: KEY, queryFn: downloads.state, staleTime: Infinity, refetchOnMount: 'always' });
}

export function useSetBatch() {
  const client = useQueryClient();
  return (batch: Batch) => client.setQueryData(KEY, batch);
}

export function useDownloadHistory() {
  return useQuery({ queryKey: ['downloads', 'history'], queryFn: downloads.history, refetchOnMount: 'always' });
}

export function useSpotifyStatus() {
  return useQuery({ queryKey: ['downloads', 'spotify'], queryFn: spotify.status });
}

export function useSpotifyLists(enabled: boolean) {
  return useQuery({ queryKey: ['spotifyPlaylists'], queryFn: spotifyImport.playlists, enabled, retry: false });
}
