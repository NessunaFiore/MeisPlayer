/** Sustituto del backend para revisar la interfaz en un navegador durante el desarrollo. */
import { DEFAULT_PRIMARY, DEFAULT_SECONDARY } from '../../styles/palette';
import type { Settings } from '../../types/generated/Settings';
import type { SettingsPatch } from '../../types/generated/SettingsPatch';

const KEY = 'meis-dev-settings';
const defaults: Settings = {
  language: null,
  theme: 'rosa',
  skin: 'standard',
  customPrimary: DEFAULT_PRIMARY,
  customSecondary: DEFAULT_SECONDARY,
  font: 'system',
  cacheLimitMb: 512,
  youtubeMusicEnabled: true,
  autoQueue: true,
  historyEnabled: true,
  youtubeHistory: true,
  autoRenewSession: true,
  lyricsOnline: false,
  closeToTray: true,
  notifications: true,
  discord: true,
  discordHideTitle: false,
  discordLyrics: false,
  linkEnabled: false,
  autoUpdateCheck: true,
  autoUpdate: true,
};

function read(): Settings {
  return { ...defaults, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') };
}

export function stubCall(command: string, args?: Record<string, unknown>): unknown {
  switch (command) {
    case 'settings_get':
      return read();
    case 'settings_patch': {
      const saved = { ...read(), ...(args?.patch as SettingsPatch) };
      localStorage.setItem(KEY, JSON.stringify(saved));
      return saved;
    }
    case 'app_info':
      return { version: '6.0.0', os: 'browser', arch: 'dev', webview: null };
    case 'ffmpeg_diagnose':
      return ['ffmpeg', 'ffprobe'].map((name) => ({ name, ok: false, version: null }));
    case 'player_state':
      return { status: 'idle', item: null, positionMs: 0, durationMs: null, volume: 0.7, muted: false, error: null };
    case 'queue_snapshot':
      return { items: [], currentItemId: null, playedIds: [], upcomingIds: [], suggestions: [], shuffle: false, repeat: 'off', version: 0 };
    case 'cache_stats':
    case 'cache_clear':
      return { usedBytes: 0, limitMb: read().cacheLimitMb };
    case 'search_tracks':
    case 'account_playlists':
    case 'playlists_list':
    case 'session_profiles':
    case 'library_songs':
    case 'library_folders':
      return [];
    case 'download_history':
      return [];
    case 'history_count':
      return 0;
    case 'download_state':
      return { jobs: [], options: { format: 'mp3', folder: '', lyrics: false }, running: false, paused: false };
    case 'spotify_status':
      return { mode: 'public', hasKeys: false, authorized: false };
    case 'link_status':
      return { listening: false, bringing: false, name: 'PC', address: null, code: null, qr: null, active: null, devices: [] };
    case 'party_status':
      return { url: null, qr: null, guests: [], by: {} };
    case 'online_status':
      return { code: null, qr: null, me: null, host: false, connected: false, room: null };
    case 'session_status':
      return { connected: false, accountName: null, photoUrl: null, expired: false, profileChosen: false };
    case 'explore_home':
      return { title: null, subtitle: null, coverUrl: null, bannerUrl: null, description: null, sections: [] };
    default:
      throw new Error(`comando sin sustituto: ${command}`);
  }
}
