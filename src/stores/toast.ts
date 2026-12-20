import { create } from 'zustand';
import type { MessageKey } from '../i18n/keys';

export type Toast = { id: number; kind: 'info' | 'error'; key: MessageKey; params?: Record<string, string> };

type ToastState = {
  toasts: Toast[];
  push: (kind: Toast['kind'], key: MessageKey, params?: Toast['params']) => void;
  dismiss: (id: number) => void;
};

let nextId = 1;

export const useToasts = create<ToastState>((set, get) => ({
  toasts: [],
  push: (kind, key, params) => {
    const id = nextId++;
    set({ toasts: [...get().toasts, { id, kind, key, params }] });
    setTimeout(() => get().dismiss(id), 4000);
  },
  dismiss: (id) => set({ toasts: get().toasts.filter((toast) => toast.id !== id) }),
}));
