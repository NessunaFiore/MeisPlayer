import type { Settings } from '../../types/generated/Settings';
import type { SettingsPatch } from '../../types/generated/SettingsPatch';
import { call } from './invoke';

export const getSettings = () => call<Settings>('settings_get');
export const patchSettings = (patch: SettingsPatch) => call<Settings>('settings_patch', { patch });
