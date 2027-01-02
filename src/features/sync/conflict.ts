import type { MessageKey } from '../../i18n/keys';
import type { SyncConflict } from '../../types/generated/SyncConflict';
import type { SyncOption } from '../../types/generated/SyncOption';

type Translate = (key: MessageKey, values?: Record<string, string>) => string;

const SETTINGS: Record<string, MessageKey> = {
  language: 'settings.language',
  theme: 'settings.theme',
  customPrimary: 'settings.primary',
  customSecondary: 'settings.secondary',
  font: 'settings.font',
  autoQueue: 'settings.autoQueue',
  lyricsOnline: 'settings.lyricsOnline',
};

/** What changed on two devices, in words. */
export function subjectOf(conflict: SyncConflict, t: Translate): string {
  if (conflict.kind === 'name') return t('sync.clashName');
  if (conflict.kind === 'song') return t('sync.clashSong', { song: conflict.subject, list: conflict.list || t('playlists.favorites') });
  const label = SETTINGS[conflict.subject];
  return t('sync.clashSetting', { setting: label ? t(label) : conflict.subject });
}

export function valueOf(conflict: SyncConflict, option: SyncOption, t: Translate): string {
  if (conflict.kind === 'song') return t(option.value === 'true' ? 'sync.keep' : 'sync.remove');
  if (conflict.kind === 'setting' && option.value === 'true') return t('sync.on');
  if (conflict.kind === 'setting' && option.value === 'false') return t('sync.off');
  return option.value;
}
