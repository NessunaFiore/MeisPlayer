import { expect, it } from 'vitest';
import { searchingKey } from './linkKind';

it('dice qué se busca según el enlace', () => {
  expect(searchingKey('https://open.spotify.com/intl-es/album/1')).toBe('downloads.findingAlbum');
  expect(searchingKey('spotify:playlist:1')).toBe('downloads.findingPlaylist');
  expect(searchingKey('https://youtube.com/playlist?list=PL1')).toBe('downloads.findingPlaylist');
  expect(searchingKey('https://youtube.com/watch?v=a&list=RDa')).toBe('downloads.findingTrack');
  expect(searchingKey('https://youtu.be/a')).toBe('downloads.findingTrack');
});
