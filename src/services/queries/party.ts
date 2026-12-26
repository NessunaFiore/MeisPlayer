import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import type { PartyStatus } from '../../types/generated/PartyStatus';
import { subscribe } from '../ipc/events';
import { party } from '../ipc/party';

export function useParty() {
  return useQuery({ queryKey: ['party'], queryFn: party.status, staleTime: Infinity });
}

/** Se monta una vez: invitados que entran, salen o piden canciones. */
export function usePartyEvents() {
  const client = useQueryClient();
  useEffect(() => subscribe<PartyStatus>('party://changed', (status) => client.setQueryData(['party'], status)), [client]);
}
