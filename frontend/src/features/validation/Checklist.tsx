import { Check, X } from 'lucide-react'

import { Badge } from '@/components/ui/Badge'
import { useT, type TranslationKey } from '@/i18n'
import type { StoreValidation, ValidationGroup, ValidationItem, ValidationStatus } from '@/types/api'
import { cn } from '@/utils/cn'

import { InfoHint } from './InfoHint'

/** The store readiness protocol's checklist (24 Dec 2026), shared by the
 * owner's tab and the admin card, grouped the way a coach walks through it. */
export const STATUS_KEYS: Record<ValidationStatus, TranslationKey> = {
  NOT_REQUESTED: 'validation.status.NOT_REQUESTED',
  REQUESTED: 'validation.status.REQUESTED',
  VALIDATED: 'validation.status.VALIDATED',
  RETURNED: 'validation.status.RETURNED',
}

export const GROUPS: ValidationGroup[] = ['page', 'offer', 'proof', 'customers', 'content', 'whatsapp', 'results']

export const itemLabel = (key: string) => `validation.item.${key}` as TranslationKey
export const itemHint = (key: string) => `validation.hint.${key}` as TranslationKey

const SOURCE_KEYS: Record<ValidationItem['source'], TranslationKey> = {
  auto: 'validation.source.auto',
  owner: 'validation.source.owner',
  staff: 'validation.source.staff',
}

export function ScoreBar({ data }: { data: StoreValidation }) {
  const t = useT()
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-ink-700">
          <InfoHint label={<span className="ltr-nums text-2xl font-bold text-ink-900">{data.score}%</span>} hint={t('validation.scoreHint')} />
        </span>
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
    <div className="space-y-5">
      {GROUPS.map((group) => {
        const lines = items.filter((item) => item.group === group)
        if (!lines.length) return null
        const passed = lines.filter((item) => item.passed).length
        return (
          <section key={group}>
            <h4 className="mb-2 flex items-start justify-between gap-2 text-sm font-bold text-ink-900">
              <InfoHint
                label={t(`validation.group.${group}` as TranslationKey)}
                hint={t(`validation.groupHint.${group}` as TranslationKey)}
              />
              <span className="ltr-nums shrink-0 text-xs font-semibold text-ink-500">
                {passed}/{lines.length}
              </span>
            </h4>
            <ul className="space-y-1.5">
              {lines.map((item) => (
                <li key={item.key} className="flex items-start gap-2 text-sm">
                  {item.passed ? (
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-olive-600" aria-hidden="true" />
                  ) : (
                    <X className="mt-0.5 h-4 w-4 shrink-0 text-clay-600" aria-hidden="true" />
                  )}
                  <span className={cn('min-w-0 flex-1', item.passed ? 'text-ink-700' : 'text-ink-900')}>
                    <InfoHint
                      label={
                        <>
                          {t(itemLabel(item.key))}
                          {item.value !== null ? (
                            <span className="ms-1.5 ltr-nums text-ink-500">({item.value})</span>
                          ) : null}
                        </>
                      }
                      hint={t(itemHint(item.key))}
                    />
                    <span className="block text-xs text-ink-400">
                      {t(SOURCE_KEYS[item.source])}
                      {item.required ? (
                        <span className="ms-2 font-semibold text-clay-700">{t('validation.required')}</span>
                      ) : null}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}
