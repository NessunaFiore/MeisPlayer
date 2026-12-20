import { isTauri } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';

/** Suscribe a un evento del backend; devuelve la función para dejar de escuchar. */
export function subscribe<T>(event: string, handler: (payload: T) => void): () => void {
  if (!isTauri()) return () => undefined;
  const pending = listen<T>(event, (message) => handler(message.payload));
  return () => {
    void pending.then((unlisten) => unlisten());
  };
}
