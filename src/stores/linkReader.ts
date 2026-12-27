import { create } from 'zustand';

type State = {
  input: string;
  /** Se está leyendo el enlace; sigue aunque se cambie de pestaña. */
  reading: boolean;
  offerPublic: boolean;
};

/** Vive fuera de la pantalla: al volver a Descargas se ve por dónde va. */
export const useLinkReader = create<State>(() => ({ input: '', reading: false, offerPublic: false }));
