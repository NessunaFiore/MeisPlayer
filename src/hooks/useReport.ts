import { errorKey } from '../features/player/errorKey';
import type { AppError } from '../services/ipc/invoke';
import { useToasts } from '../stores/toast';

/** Ejecuta una acción del backend y muestra el motivo si falla. */
export function useReport() {
  const push = useToasts((s) => s.push);
  return async (action: Promise<unknown>): Promise<boolean> => {
    try {
      await action;
      return true;
    } catch (error) {
      push('error', errorKey((error as Partial<AppError>).code ?? 'generic'));
      return false;
    }
  };
}
