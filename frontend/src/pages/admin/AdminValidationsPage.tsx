import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { Badge } from '@/components/ui/Badge'
import { Card, CardBody } from '@/components/ui/Card'
import { Skeleton } from '@/components/ui/Skeleton'
import { EmptyState, ErrorState } from '@/components/ui/States'
import { STATUS_KEYS } from '@/features/validation/Checklist'
import { useI18n, type TranslationKey } from '@/i18n'
import { adminApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import type { ValidationStatus } from '@/types/api'
import { cn } from '@/utils/cn'
import { formatDate } from '@/utils/format'

type Filter = Exclude<ValidationStatus, 'NOT_REQUESTED'> | 'ALL'
const FILTERS: { value: Filter; labelKey: TranslationKey }[] = [
  { value: 'REQUESTED', labelKey: 'validation.status.REQUESTED' },
  { value: 'RETURNED', labelKey: 'validation.status.RETURNED' },
  { value: 'VALIDATED', labelKey: 'validation.status.VALIDATED' },
  { value: 'ALL', labelKey: 'validation.filterAll' },
]

/** The store readiness protocol's queue (24 Dec 2026): requests waiting,
 * and every approved shop ranked by score. */
export function AdminValidationsPage() {
  const { t, locale } = useI18n()
  const [filter, setFilter] = useState<Filter>('REQUESTED')
  const rows = useQuery({
    queryKey: queryKeys.adminValidations(filter),
    queryFn: () => adminApi.validations(filter),
  })

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl">{t('validation.adminTitle')}</h1>
        <p className="mt-1 text-sm text-ink-500">{t('validation.adminSubtitle')}</p>
      </header>
      <div className="flex flex-wrap gap-2">
        {FILTERS.map(({ value, labelKey }) => (
          <button
            key={value}
            type="button"
            onClick={() => setFilter(value)}
            className={cn(
              'rounded-full px-4 py-2 text-sm font-semibold',
              filter === value ? 'bg-ink-900 text-white' : 'bg-sand-100 text-ink-700 hover:bg-sand-200',
            )}
          >
            {t(labelKey)}
          </button>
        ))}
      </div>
      {rows.isLoading ? (
        <Skeleton className="h-64 rounded-2xl" />
      ) : rows.isError ? (
        <ErrorState error={rows.error} onRetry={() => void rows.refetch()} />
      ) : !rows.data?.length ? (
        <EmptyState title={t('validation.empty')} />
      ) : (
        <Card>
          <CardBody className="divide-y divide-ink-100 p-0">
            {rows.data.map((row) => (
              <Link
                key={row.business_id}
                to={`/admin/businesses/${row.business_id}`}
                className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-sand-50"
              >
                <span className="min-w-0">
                  <span className="block truncate font-semibold text-ink-900">{row.name}</span>
                  {row.requested_at ? (
                    <span className="text-xs text-ink-500">{formatDate(row.requested_at, locale)}</span>
                  ) : null}
                </span>
                <span className="flex shrink-0 items-center gap-2">
                  <Badge>{t(STATUS_KEYS[row.status])}</Badge>
                  <span className="ltr-nums w-12 text-end font-bold text-ink-900">{row.score}%</span>
                </span>
              </Link>
            ))}
          </CardBody>
        </Card>
      )}
    </div>
  )
}
