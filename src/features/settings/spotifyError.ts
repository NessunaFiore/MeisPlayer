import type { MessageKey } from '../../i18n/keys';
import { errorKey } from '../player/errorKey';

const REASONS: Record<string, MessageKey> = {
  forbidden: 'spotify.errorForbidden',
  auth_required: 'spotify.errorAuth',
  not_found: 'spotify.errorPrivate',
  source_unavailable: 'spotify.errorPrivate',
  network: 'spotify.errorNetwork',
  generic: 'spotify.errorOther',
};

/** Los mismos códigos hablan de canciones en el resto de la aplicación. */
export const spotifyErrorKey = (code: string): MessageKey => REASONS[code] ?? errorKey(code);

export const codeOf = (error: unknown) => (error as { code?: string } | null)?.code ?? 'generic';
