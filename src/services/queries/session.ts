import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import type { SessionStatus } from '../../types/generated/SessionStatus';
import { subscribe } from '../ipc/events';
import { session } from '../ipc/session';

export function useSession() {
  return useQuery({ queryKey: ['session'], queryFn: session.status });
}

/** Al cambiar la sesión, lo que depende de la cuenta se vuelve a pedir. */
export function useSessionEvents() {
  const client = useQueryClient();
  useEffect(
    () =>
      subscribe<SessionStatus>('session://changed', (status) => {
        client.setQueryData(['session'], status);
        void client.invalidateQueries({ queryKey: ['explore'] });
        void client.invalidateQueries({ queryKey: ['accountPlaylists'] });
        void client.invalidateQueries({ queryKey: ['profiles'] });
      }),
    [client],
  );
}
