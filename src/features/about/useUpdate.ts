import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { create } from 'zustand';
import { updates } from '../../services/ipc/update';
import { useToasts } from '../../stores/toast';
import type { Settings } from '../../types/generated/Settings';

/** Una sola instalación a la vez, se pulse donde se pulse. */
export const useInstall = create<{ busy: boolean; setBusy: (busy: boolean) => void }>((set) => ({
  busy: false,
  setBusy: (busy) => set({ busy }),
}));

/** La comprobación se comparte: el aviso del arranque y "Acerca de" ven lo mismo. */
export function useUpdate(enabled: boolean) {
  return useQuery({ queryKey: ['update'], queryFn: updates.check, enabled, staleTime: Infinity, retry: false });
}

/** Versión ya descargada y comprobada, lista para instalar. */
export function useReadyUpdate(enabled: boolean) {
  return useQuery({ queryKey: ['update-ready'], queryFn: updates.download, enabled, staleTime: Infinity, retry: false });
}

/** Al abrir busca, y en automático también descarga; instalar lo decide quien la usa. */
export function useUpdateNotice(settings: Settings | undefined) {
  const auto = !!settings?.autoUpdate;
  const version = useUpdate(auto || !!settings?.autoUpdateCheck).data?.version;
  const download = useReadyUpdate(auto && !!version);
  const push = useToasts((s) => s.push);
  // El tema Vinilo no tiene barra superior, así que allí el aviso sustituye al botón.
  const notice = !!version && (!auto || download.isError || (download.isSuccess && settings?.skin === 'vinyl'));
  useEffect(() => {
    if (notice) push('info', 'update.notice');
  }, [notice, push]);
}
