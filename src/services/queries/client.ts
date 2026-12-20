import { QueryClient } from '@tanstack/react-query';

/** Único cliente: los menús contextuales también invalidan datos. */
export const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: false } },
});
