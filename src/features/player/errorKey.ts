import { locales } from '../../i18n';
import type { MessageKey } from '../../i18n/keys';

/** Clave del mensaje para un código de error del backend. */
export function errorKey(code: string): MessageKey {
  const key = `error.${code}`;
  return key in locales.es ? (key as MessageKey) : 'error.generic';
}
