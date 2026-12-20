import type { AppInfo } from '../../types/generated/AppInfo';
import type { ToolStatus } from '../../types/generated/ToolStatus';
import { call } from './invoke';

export const getAppInfo = () => call<AppInfo>('app_info');
export const diagnoseFfmpeg = () => call<ToolStatus[]>('ffmpeg_diagnose');
