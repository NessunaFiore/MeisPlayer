import { expect, it } from 'vitest';
import type { CollectionKind } from '../../types/generated/CollectionKind';
import { look } from './kind';

const card = (kind: CollectionKind, subtitle: string) =>
  look({ kind, subtitle, id: '', params: null, title: '', coverUrl: null });

it('recognises each kind by its shape, without naming it', () => {
  expect(card('playlist', 'Lista de reproducción • Ana')).toEqual({ shape: 'stack', subtitle: 'Ana' });
  expect(card('album', 'Single • Ana')).toEqual({ shape: 'disc', subtitle: 'Ana' });
  expect(card('artist', 'Artista • 4 M')).toEqual({ subtitle: '' });
});

it('keeps subtitles that only look like a kind', () => {
  expect(card('playlist', 'Bad Bunny, KAROL G').subtitle).toBe('Bad Bunny, KAROL G');
  expect(card('album', 'Mixed Emotions • 2020').subtitle).toBe('Mixed Emotions • 2020');
});
