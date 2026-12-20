import { isTauri } from '@tauri-apps/api/core';
import type { Skin } from '../../types/generated/Skin';
import { call } from './invoke';
import { patchSettings } from './settings';

/** En la app, Rust guarda y reinicia; en el navegador de desarrollo basta recargar. */
export async function setSkin(skin: Skin): Promise<void> {
  if (isTauri()) {
    await call<null>('app_set_skin', { skin });
    return;
  }
  await patchSettings({ skin });
  window.location.reload();
}
