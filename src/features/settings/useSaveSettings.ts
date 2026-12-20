import { usePatchSettings } from '../../services/queries/settings';
import { useToasts } from '../../stores/toast';
import type { SettingsPatch } from '../../types/generated/SettingsPatch';

export function useSaveSettings() {
  const { mutate } = usePatchSettings();
  const push = useToasts((s) => s.push);
  return (patch: SettingsPatch) => mutate(patch, { onError: () => push('error', 'toast.saveFailed') });
}
