import type { UseQueryResult } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { useT } from '../../../i18n';
import { Skeleton } from '../Skeleton/Skeleton';
import { EmptyState, ErrorState } from './StateView';

type Props<T> = {
  query: UseQueryResult<T[]>;
  shape: 'card' | 'row';
  children: (items: T[]) => ReactNode;
};

/** Cubre los cuatro estados de cualquier pantalla con datos. */
export function QueryView<T>({ query, shape, children }: Props<T>) {
  const t = useT();
  if (query.isPending) return <Skeleton shape={shape} count={8} label={t('state.loading')} />;
  if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
  if (query.data.length === 0) return <EmptyState />;
  return <>{children(query.data)}</>;
}
