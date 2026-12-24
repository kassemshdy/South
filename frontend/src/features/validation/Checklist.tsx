import { Check, X } from 'lucide-react'

import { Badge } from '@/components/ui/Badge'
import { useT, type TranslationKey } from '@/i18n'
import type { StoreValidation, ValidationItem, ValidationStatus } from '@/types/api'
import { cn } from '@/utils/cn'

/** The store readiness protocol's checklist (24 Dec 2026), shared by the
 * owner's tab and the admin card. */
export const STATUS_KEYS: Record<ValidationStatus, TranslationKey> = {
  NOT_REQUESTED: 'validation.status.NOT_REQUESTED',
  REQUESTED: 'validation.status.REQUESTED',
  VALIDATED: 'validation.status.VALIDATED',
  RETURNED: 'validation.status.RETURNED',
}

const SOURCES: { source: ValidationItem['source']; labelKey: TranslationKey }[] = [
  { source: 'auto', labelKey: 'validation.group.auto' },
  { source: 'owner', labelKey: 'validation.group.owner' },
  { source: 'staff', labelKey: 'validation.group.staff' },
]

export function ScoreBar({ data }: { data: StoreValidation }) {
  const t = useT()
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="ltr-nums text-2xl font-bold text-ink-900">{data.score}%</span>
        <Badge>{t(STATUS_KEYS[data.status])}</Badge>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-sand-100">
        <div
          className={cn('h-full rounded-full', data.status === 'VALIDATED' ? 'bg-olive-600' : 'bg-brand-600')}
          style={{ width: `${data.score}%` }}
        />
      </div>
    </div>
  )
}

export function Checklist({ items }: { items: ValidationItem[] }) {
  const t = useT()
  return (
    <div className="space-y-4">
      {SOURCES.map(({ source, labelKey }) => (
        <div key={source}>
          <p className="mb-2 text-sm font-semibold text-ink-500">{t(labelKey)}</p>
          <ul className="space-y-1.5">
            {items
              .filter((item) => item.source === source)
              .map((item) => (
                <li key={item.key} className="flex items-start gap-2 text-sm">
                  {item.passed ? (
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-olive-600" aria-hidden="true" />
                  ) : (
                    <X className="mt-0.5 h-4 w-4 shrink-0 text-clay-600" aria-hidden="true" />
                  )}
                  <span className={item.passed ? 'text-ink-700' : 'text-ink-900'}>
                    {t(`validation.item.${item.key}` as TranslationKey)}
                    {item.value !== null ? (
                      <span className="ms-1.5 ltr-nums text-ink-500">({item.value})</span>
                    ) : null}
                    {item.required ? (
                      <span className="ms-1.5 text-xs text-clay-700">{t('validation.required')}</span>
                    ) : null}
                  </span>
                </li>
              ))}
          </ul>
        </div>
      ))}
    </div>
  )
}
