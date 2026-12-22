import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { Field } from '@/components/ui/Field'
import { Input } from '@/components/ui/Input'
import { useT } from '@/i18n'
import type { Currency, DeliveryTerms } from '@/types/api'

/** What the form sends: every field, so a cleared one is cleared. */
export type DeliveryPayload = Omit<DeliveryTerms, 'pickup_available'> & { pickup_available: boolean }

/**
 * A shop's delivery terms (the owners' request, 22 Dec 2026). The same form
 * is the owner's delivery tab and the card on the admin review page; only
 * `onSubmit` differs.
 */
export function DeliveryForm({
  terms,
  pending,
  submitLabel,
  onSubmit,
}: {
  terms: DeliveryTerms
  pending?: boolean
  submitLabel: string
  onSubmit: (payload: DeliveryPayload) => void
}) {
  const t = useT()
  const [available, setAvailable] = useState<'' | 'yes' | 'no'>(
    terms.delivery_available === true ? 'yes' : terms.delivery_available === false ? 'no' : '',
  )
  const [fee, setFee] = useState(terms.delivery_fee ?? '')
  const [currency, setCurrency] = useState<Currency>(terms.delivery_currency ?? 'USD')
  const [freeOver, setFreeOver] = useState(terms.delivery_free_over ?? '')
  const [areas, setAreas] = useState(terms.delivery_areas ?? '')
  const [time, setTime] = useState(terms.delivery_time ?? '')
  const [pickup, setPickup] = useState(terms.pickup_available ?? false)

  const delivers = available === 'yes'
  const submit = (event: FormEvent) => {
    event.preventDefault()
    const amount = (value: string) => (value.trim() ? value.trim() : null)
    onSubmit({
      delivery_available: available === '' ? null : delivers,
      delivery_fee: delivers ? amount(fee) : null,
      delivery_free_over: delivers ? amount(freeOver) : null,
      delivery_currency: delivers && (fee.trim() || freeOver.trim()) ? currency : null,
      delivery_areas: delivers ? areas.trim() || null : null,
      delivery_time: delivers ? time.trim() || null : null,
      pickup_available: pickup,
    })
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-semibold text-ink-800">{t('delivery.availableLabel')}</legend>
        {(['yes', 'no', ''] as const).map((value) => (
          <label key={value || 'unset'} className="flex items-center gap-2 text-sm text-ink-700">
            <input
              type="radio"
              name="delivery_available"
              className="h-4 w-4 accent-brand-600"
              checked={available === value}
              onChange={() => setAvailable(value)}
            />
            {t(value === 'yes' ? 'delivery.yes' : value === 'no' ? 'delivery.no' : 'delivery.unset')}
          </label>
        ))}
      </fieldset>

      {delivers ? (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label={t('delivery.feeLabel')} hint={t('delivery.feeHint')}>
              {(props) => (
                <Input
                  {...props}
                  type="number"
                  inputMode="decimal"
                  min={0}
                  step="0.01"
                  dir="ltr"
                  value={fee}
                  onChange={(event) => setFee(event.target.value)}
                />
              )}
            </Field>
            <Field label={t('delivery.freeOverLabel')} hint={t('delivery.freeOverHint')}>
              {(props) => (
                <Input
                  {...props}
                  type="number"
                  inputMode="decimal"
                  min={0}
                  step="0.01"
                  dir="ltr"
                  value={freeOver}
                  onChange={(event) => setFreeOver(event.target.value)}
                />
              )}
            </Field>
            <Field label={t('delivery.currencyLabel')}>
              {(props) => (
                <select
                  {...props}
                  className="h-11 w-full rounded-xl border border-ink-200 bg-white px-3"
                  value={currency}
                  onChange={(event) => setCurrency(event.target.value as Currency)}
                >
                  <option value="USD">USD</option>
                  <option value="LBP">LBP</option>
                </select>
              )}
            </Field>
          </div>
          <Field label={t('delivery.areasLabel')} hint={t('delivery.areasHint')}>
            {(props) => (
              <Input {...props} maxLength={200} value={areas} onChange={(event) => setAreas(event.target.value)} />
            )}
          </Field>
          <Field label={t('delivery.timeLabel')} hint={t('delivery.timeHint')}>
            {(props) => (
              <Input {...props} maxLength={80} value={time} onChange={(event) => setTime(event.target.value)} />
            )}
          </Field>
        </>
      ) : null}

      <label className="flex items-start gap-2 text-sm text-ink-700">
        <input
          type="checkbox"
          className="mt-0.5 h-4 w-4 accent-brand-600"
          checked={pickup}
          onChange={(event) => setPickup(event.target.checked)}
        />
        <span>{t('delivery.pickupLabel')}</span>
      </label>

      <Button type="submit" loading={pending}>
        {submitLabel}
      </Button>
    </form>
  )
}
