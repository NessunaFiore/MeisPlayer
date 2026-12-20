import type { CacheStats } from '../../types/generated/CacheStats';
import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

export const searchTracks = (query: string) => call<Track[]>('search_tracks', { query, limit: 40 });
export const getCacheStats = () => call<CacheStats>('cache_stats');
export const clearCache = () => call<CacheStats>('cache_clear');
