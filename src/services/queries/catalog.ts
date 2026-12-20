import { useQuery } from '@tanstack/react-query';
import { useUi } from '../../stores/ui';

/**
 * Datos de ejemplo de la Fase 1. El selector de estado (solo desarrollo)
 * permite revisar las pantallas cargando, vacías y con error.
 */
export function useCatalog<T>(key: string, items: T[]) {
  const preview = useUi((state) => state.preview);
  return useQuery({
    queryKey: ['catalog', key, preview],
    queryFn: async (): Promise<T[]> => {
      if (preview === 'loading') await new Promise<never>(() => undefined);
      await new Promise((resolve) => setTimeout(resolve, 250));
      if (preview === 'error') throw new Error('preview');
      return preview === 'empty' ? [] : items;
    },
    retry: false,
  });
}
