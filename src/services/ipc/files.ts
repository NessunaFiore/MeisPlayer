import { isTauri } from '@tauri-apps/api/core';
import { open } from '@tauri-apps/plugin-dialog';

export async function pickAudioFiles(): Promise<string[]> {
  if (!isTauri()) return [];
  const extensions = ['mp3', 'flac', 'wav', 'ogg', 'oga', 'opus', 'm4a', 'm4b', 'aac', 'mp4', 'webm', 'mka', 'wma', 'aif', 'aiff', 'alac', 'caf', 'ape', 'wv', 'tta', 'mpc', 'mp2', 'ac3', 'amr', 'dsf', 'dff'];
  const chosen = await open({ multiple: true, filters: [{ name: 'Audio', extensions }] });
  return chosen ?? [];
}
