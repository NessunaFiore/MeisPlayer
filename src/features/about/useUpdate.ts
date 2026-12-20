import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { updates } from '../../services/ipc/update';
import { useToasts } from '../../stores/toast';

/** La comprobación se comparte: el aviso del arranque y "Acerca de" ven lo mismo. */
export function useUpdate(enabled: boolean) {
  return useQuery({ queryKey: ['update'], queryFn: updates.check, enabled, staleTime: Infinity, retry: false });
}

/** Al abrir solo avisa; instalar lo decide quien la usa. */
export function useUpdateNotice(enabled: boolean) {
  const version = useUpdate(enabled).data?.version;
  const push = useToasts((s) => s.push);
  useEffect(() => {
    if (version) push('info', 'update.notice');
  }, [version, push]);
}
