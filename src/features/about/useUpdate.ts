import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { create } from 'zustand';
import { updates } from '../../services/ipc/update';
import { useToasts } from '../../stores/toast';
import type { Settings } from '../../types/generated/Settings';

/** Mientras la app siga abierta, también en la bandeja, se vuelve a buscar; así un fallo de red no espera al próximo arranque. */
const AGAIN = { refetchInterval: 6 * 60 * 60 * 1000, refetchIntervalInBackground: true, staleTime: Infinity, retry: false };

/** Una sola instalación a la vez, se pulse donde se pulse. */
export const useInstall = create<{ busy: boolean; setBusy: (busy: boolean) => void }>((set) => ({
  busy: false,
  setBusy: (busy) => set({ busy }),
}));

/** La comprobación se comparte: el aviso del arranque y "Acerca de" ven lo mismo. */
export function useUpdate(enabled: boolean) {
  return useQuery({ queryKey: ['update'], queryFn: updates.check, enabled, ...AGAIN });
}

/** Versión ya descargada y comprobada, lista para instalar. */
export function useReadyUpdate(enabled: boolean) {
  return useQuery({ queryKey: ['update-ready'], queryFn: updates.download, enabled, ...AGAIN });
}

/** Al abrir y cada pocas horas busca, y en automático también descarga; instalar lo decide quien la usa. */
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
