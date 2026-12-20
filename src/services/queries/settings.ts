import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import type { Settings } from '../../types/generated/Settings';
import { subscribe } from '../ipc/events';
import { getSettings, patchSettings } from '../ipc/settings';

const KEY = ['settings'];

export function useSettings() {
  return useQuery({ queryKey: KEY, queryFn: getSettings, staleTime: Infinity });
}

export function usePatchSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: patchSettings,
    onSuccess: (saved) => client.setQueryData(KEY, saved),
  });
}

/** Mantiene los ajustes al día cuando cambian desde otra ventana. */
export function useSettingsSync() {
  const client = useQueryClient();
  useEffect(
    () => subscribe<Settings>('settings://changed', (next) => client.setQueryData(KEY, next)),
    [client],
  );
}
