import { isTauri } from '@tauri-apps/api/core';
import { open } from '@tauri-apps/plugin-dialog';

export async function pickAudioFiles(): Promise<string[]> {
  if (!isTauri()) return [];
  const extensions = ['mp3', 'flac', 'wav', 'ogg', 'opus', 'm4a', 'aac', 'mp4', 'wma', 'aiff'];
  const chosen = await open({ multiple: true, filters: [{ name: 'Audio', extensions }] });
  return chosen ?? [];
}
