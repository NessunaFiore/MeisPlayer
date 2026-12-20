import { describe, expect, it } from 'vitest';
import { locales, translate } from './index';

describe('traducciones', () => {
  it('todos los idiomas tienen las mismas claves', () => {
    const expected = Object.keys(locales.es).sort();
    for (const [language, messages] of Object.entries(locales)) {
      expect(Object.keys(messages).sort(), language).toEqual(expected);
    }
  });

  it('interpola parámetros', () => {
    expect(translate('en', 'about.version', { version: '6.0.0' })).toBe('Version 6.0.0');
  });
});
