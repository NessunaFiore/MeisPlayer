import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { useToasts } from '../../stores/toast';
import type { LinkStatus } from '../../types/generated/LinkStatus';
import { subscribe } from '../ipc/events';
import { link } from '../ipc/link';

export function useLink() {
  return useQuery({ queryKey: ['link'], queryFn: link.status, staleTime: Infinity });
}

/** Se monta una vez: mantiene al día lo que cuentan los teléfonos. */
export function useLinkEvents() {
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  useEffect(() => {
    const stops = [
      subscribe<LinkStatus>('link://changed', (status) => {
        const before = client.getQueryData<LinkStatus>(['link']);
        client.setQueryData(['link'], status);
        const hosts = (all?: LinkStatus) => all?.devices.filter((d) => d.playback?.party) ?? [];
        const known = new Set(hosts(before).map((d) => d.id));
        hosts(status).filter((d) => !known.has(d.id)).forEach((d) => push('info', 'party.remote', { name: d.name }));
      }),
      subscribe('link://refused', () => push('error', 'link.refused')),
    ];
    return () => stops.forEach((stop) => stop());
  }, [client, push]);
}
