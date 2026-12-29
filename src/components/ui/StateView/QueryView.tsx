import type { UseQueryResult } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { Waiting } from '../Skeleton/Skeleton';
import { EmptyState, ErrorState } from './StateView';

type Props<T> = {
  query: UseQueryResult<T[]>;
  /** Silueta de esta pantalla, con las medidas de lo que va a llegar. */
  skeleton: ReactNode;
  children: (items: T[]) => ReactNode;
};

/** Cubre los cuatro estados de cualquier pantalla con datos. */
export function QueryView<T>({ query, skeleton, children }: Props<T>) {
  if (query.isPending) return <Waiting>{skeleton}</Waiting>;
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  if (query.data.length === 0) return <EmptyState />;
  return <>{children(query.data)}</>;
}
