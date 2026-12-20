import { useCallback } from 'react';
import { useSettings } from '../services/queries/settings';
import type { Language } from '../types/generated/Language';
import type { MessageKey } from './keys';
import en from './locales/en.json';
import es from './locales/es.json';
import it from './locales/it.json';
import pt from './locales/pt.json';

export const locales: Record<Language, Record<MessageKey, string>> = { es, en, pt, it };

export function translate(language: Language, key: MessageKey, params?: Record<string, string>): string {
  const text = locales[language][key] ?? es[key];
  if (!params) return text;
  return text.replace(/\{(\w+)\}/g, (whole, name: string) => params[name] ?? whole);
}

export function useT() {
  const language = useSettings().data?.language ?? 'es';
  return useCallback(
    (key: MessageKey, params?: Record<string, string>) => translate(language, key, params),
    [language],
  );
}
