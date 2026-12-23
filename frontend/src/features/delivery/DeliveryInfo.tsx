import { Store, Truck } from 'lucide-react'

import { useT } from '@/i18n'
import type { DeliveryTerms } from '@/types/api'
import { formatPrice } from '@/utils/format'

/**
 * A shop's delivery terms for visitors (22 Dec 2026): on the shop page, on
 * each product and in the order form. Nothing at all when the shop said
 * nothing, so an empty box never suggests there is no delivery.
 */
export function DeliveryInfo({ terms, className }: { terms: DeliveryTerms; className?: string }) {
  const t = useT()
  const said = terms.delivery_available !== null && terms.delivery_available !== undefined
  if (!said && !terms.pickup_available) return null

  const currency = terms.delivery_currency ?? 'USD'
  const fee = formatPrice(terms.delivery_fee ?? null, currency)
  const freeOver = formatPrice(terms.delivery_free_over ?? null, currency)
  const lines: string[] = []
  if (terms.delivery_available) {
    lines.push(fee ? t('delivery.showFee', { fee }) : t('delivery.showAvailable'))
    if (freeOver) lines.push(t('delivery.showFreeOver', { amount: freeOver }))
    if (terms.delivery_areas) lines.push(t('delivery.showAreas', { areas: terms.delivery_areas }))
    if (terms.delivery_time) lines.push(t('delivery.showTime', { time: terms.delivery_time }))
  } else if (terms.delivery_available === false) {
    lines.push(t('delivery.showNone'))
  }

  return (
    <div className={`rounded-xl border border-ink-100 bg-sand-50 p-4 text-sm ${className ?? ''}`}>
      <p className="mb-1.5 flex items-center gap-2 font-semibold text-ink-900">
        <Truck className="h-4 w-4 text-olive-700" aria-hidden="true" />
        {t('delivery.heading')}
      </p>
      <ul className="space-y-1 text-ink-700">
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
        {terms.pickup_available ? (
          <li className="flex items-center gap-1.5">
            <Store className="h-3.5 w-3.5" aria-hidden="true" />
            {t('delivery.showPickup')}
          </li>
        ) : null}
      </ul>
    </div>
  )
}
