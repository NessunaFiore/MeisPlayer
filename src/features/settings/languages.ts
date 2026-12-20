import type { Language } from '../../types/generated/Language';

/** Cada idioma se muestra con su propio nombre. */
export const LANGUAGES: { value: Language; label: string }[] = [
  { value: 'es', label: 'Español' },
  { value: 'en', label: 'English' },
  { value: 'pt', label: 'Português' },
  { value: 'it', label: 'Italiano' },
];
