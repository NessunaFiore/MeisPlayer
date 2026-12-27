import { errorKey } from '../features/player/errorKey';
import type { AppError } from '../services/ipc/invoke';
import type { MessageKey } from '../i18n/keys';
import { useToasts } from '../stores/toast';

/** Ejecuta una acción del backend y muestra el motivo si falla. */
export function useReport(keyOf: (code: string) => MessageKey = errorKey) {
  const push = useToasts((s) => s.push);
  return async (action: Promise<unknown>): Promise<boolean> => {
    try {
      await action;
      return true;
    } catch (error) {
      push('error', keyOf((error as Partial<AppError>).code ?? 'generic'));
      return false;
    }
  };
}
