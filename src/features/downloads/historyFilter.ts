import type { DownloadRecord } from '../../types/generated/DownloadRecord';

export type Status = 'all' | 'done' | 'failed' | 'missing';
export type Sort = 'date' | 'title' | 'artist';

export type Filter = { text: string; artist: string; status: Status; from: string; to: string; sort: Sort };

export const emptyFilter: Filter = { text: '', artist: '', status: 'all', from: '', to: '', sort: 'date' };

const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

export function statusOf(record: DownloadRecord): Exclude<Status, 'all'> {
  if (record.failed) return 'failed';
  return record.missing ? 'missing' : 'done';
}

export function filterHistory(records: DownloadRecord[], filter: Filter): DownloadRecord[] {
  const text = plain(filter.text.trim());
  const artist = plain(filter.artist.trim());
  const found = records.filter((record) => {
    const day = record.date.slice(0, 10);
    return (
      plain(`${record.song.title} ${record.song.album}`).includes(text) &&
      plain(record.song.artist).includes(artist) &&
      (filter.status === 'all' || statusOf(record) === filter.status) &&
      (filter.from === '' || day >= filter.from) &&
      (filter.to === '' || day <= filter.to)
    );
  });
  const { sort } = filter;
  // Por fecha ya llegan ordenados desde el backend.
  return sort === 'date' ? found : found.sort((a, b) => a.song[sort].localeCompare(b.song[sort]));
}
