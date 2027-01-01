import { beforeEach, expect, it } from 'vitest';
import { NEWS, useNews } from './news';

beforeEach(() => useNews.setState({ seen: null, themes: false }));

it('las novedades se cuentan una vez', () => {
  expect(useNews.getState().seen).not.toBe(NEWS);
  useNews.getState().markSeen();
  expect(useNews.getState().seen).toBe(NEWS);
});
