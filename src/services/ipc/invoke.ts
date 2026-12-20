import { invoke, isTauri } from '@tauri-apps/api/core';

export type AppError = { code: string; retryable: boolean };

/** Único punto de llamada al backend. En el navegador (solo desarrollo) usa un sustituto. */
export async function call<T>(command: string, args?: Record<string, unknown>): Promise<T> {
  if (import.meta.env.DEV && !isTauri()) {
    const { stubCall } = await import('./browserStub');
    return stubCall(command, args) as T;
  }
  return invoke<T>(command, args);
}
