import { isTauri } from '@tauri-apps/api/core';
import { useEffect } from 'react';
import { connectPlayer } from '../../stores/player';
import { AudioEngine } from './AudioEngine';
import { useMediaSession } from './useMediaSession';

/** Conecta la ventana principal con el reproductor del backend. */
export function usePlayback() {
  useMediaSession();
  useEffect(() => {
    const disconnect = connectPlayer();
    const engine = isTauri() ? new AudioEngine() : null;
    void engine?.connect();
    return () => {
      disconnect();
      engine?.dispose();
    };
  }, []);
}
