import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import type { MessageKey } from '../../i18n/keys';
import { useToasts } from '../../stores/toast';
import type { OnlineStatus } from '../../types/generated/OnlineStatus';
import { subscribe } from '../ipc/events';
import { online } from '../ipc/online';

const REFUSED: Partial<Record<string, MessageKey>> = { dup: 'online.dup', full: 'online.queueFull', fast: 'online.fast' };
const ENDED: Partial<Record<string, MessageKey>> = { over: 'online.over', full: 'online.full' };

export function useOnline() {
  return useQuery({ queryKey: ['online'], queryFn: online.status, staleTime: Infinity });
}

/** Se monta una vez: lo que pasa en la sala y los avisos de cuando algo no se pudo. */
export function useOnlineEvents() {
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  useEffect(() => {
    const stops = [
      subscribe<OnlineStatus>('online://changed', (status) => client.setQueryData(['online'], status)),
      subscribe<null>('online://added', () => push('info', 'online.added')),
      subscribe<string>('online://refused', (why) => push('error', REFUSED[why] ?? 'online.refused')),
      subscribe<string>('online://ended', (why) => push('info', ENDED[why] ?? 'online.lost')),
    ];
    return () => stops.forEach((stop) => stop());
  }, [client, push]);
}
