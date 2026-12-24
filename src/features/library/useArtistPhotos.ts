import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { artists } from '../../services/ipc/artists';
import { subscribe } from '../../services/ipc/events';

/** Fotos de artista; se actualizan solas según las va guardando la aplicación. */
export function useArtistPhotos(songCount: number, enabled: boolean): Record<string, string> {
  const client = useQueryClient();
  useEffect(() => {
    if (!enabled) return;
    return subscribe('artists://changed', () => void client.invalidateQueries({ queryKey: ['artistPhotos'] }));
  }, [client, enabled]);
  // Con otro número de canciones se vuelve a preguntar: avisa al fondo de que hay artistas nuevos.
  return useQuery({ queryKey: ['artistPhotos', songCount], queryFn: artists.photos, enabled }).data ?? {};
}
