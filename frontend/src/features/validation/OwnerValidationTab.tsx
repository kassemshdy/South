import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Field } from '@/components/ui/Field'
import { Input } from '@/components/ui/Input'
import { ErrorState, InlineSpinner } from '@/components/ui/States'
import { useToast } from '@/components/ui/Toast'
import { useT } from '@/i18n'
import { ApiError } from '@/services/api/client'
import { ownerApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'

import { Checklist, ScoreBar } from './Checklist'

/**
 * The owner's half of the readiness protocol (24 Dec 2026): what is done,
 * what is missing, what they declare, and the request. Only staff validate.
 */
export function OwnerValidationTab({ businessId }: { businessId: string }) {
  const t = useT()
  const toast = useToast()
  const queryClient = useQueryClient()
  const key = queryKeys.myValidation(businessId)
  const data = useQuery({ queryKey: key, queryFn: () => ownerApi.validation(businessId) })

  const [whatsappBusiness, setWhatsappBusiness] = useState(false)
  const [runsAds, setRunsAds] = useState(false)
  const [posts, setPosts] = useState('')
  const [views, setViews] = useState('')
  useEffect(() => {
    if (!data.data) return
    setWhatsappBusiness(data.data.whatsapp_business)
    setRunsAds(data.data.runs_ads)
    setPosts(data.data.posts_per_week?.toString() ?? '')
    setViews(data.data.avg_views?.toString() ?? '')
  }, [data.data])

  const onError = (error: unknown) =>
    toast.error(t('edit.saveFailed'), error instanceof ApiError ? error.message : undefined)
  const save = useMutation({
    mutationFn: () =>
      ownerApi.declareValidation(businessId, {
        whatsapp_business: whatsappBusiness,
        runs_ads: runsAds,
        posts_per_week: posts.trim() ? Number(posts) : null,
        avg_views: views.trim() ? Number(views) : null,
      }),
    onSuccess: (result) => {
      queryClient.setQueryData(key, result)
      toast.success(t('edit.saved'))
    },
    onError,
  })
  const ask = useMutation({
    mutationFn: () => ownerApi.requestValidation(businessId),
    onSuccess: (result) => {
      queryClient.setQueryData(key, result)
      toast.success(t('validation.requested'))
    },
    onError,
  })

  if (data.isLoading) return <InlineSpinner />
  if (data.isError || !data.data)
    return <ErrorState error={data.error} onRetry={() => void data.refetch()} />
  const v = data.data

  return (
    <div className="space-y-6">
      <p className="text-sm text-ink-500">{t('validation.ownerIntro')}</p>
      <ScoreBar data={v} />
      {v.status === 'RETURNED' && v.staff_notes ? (
        <div className="rounded-xl border border-clay-200 bg-clay-50 p-3.5 text-sm text-clay-800">
          <p className="font-semibold">{t('validation.returnedNotes')}</p>
          <p className="mt-1 whitespace-pre-line">{v.staff_notes}</p>
        </div>
      ) : null}
      <Checklist items={v.items} />

      <form
        className="space-y-4 border-t border-ink-100 pt-6"
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate()
        }}
      >
        <h3 className="font-bold text-ink-900">{t('validation.declareHeading')}</h3>
        <label className="flex items-center gap-3 text-sm text-ink-700">
          <input
            type="checkbox"
            className="h-4 w-4 accent-brand-600"
            checked={whatsappBusiness}
            onChange={(event) => setWhatsappBusiness(event.target.checked)}
          />
          {t('validation.item.whatsapp_business')}
        </label>
        <label className="flex items-center gap-3 text-sm text-ink-700">
          <input
            type="checkbox"
            className="h-4 w-4 accent-brand-600"
            checked={runsAds}
            onChange={(event) => setRunsAds(event.target.checked)}
          />
          {t('validation.item.ads')}
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('validation.postsLabel')}>
            {(props) => (
              <Input {...props} type="number" min={0} max={100} dir="ltr" value={posts} onChange={(event) => setPosts(event.target.value)} />
            )}
          </Field>
          <Field label={t('validation.viewsLabel')}>
            {(props) => (
              <Input {...props} type="number" min={0} dir="ltr" value={views} onChange={(event) => setViews(event.target.value)} />
            )}
          </Field>
        </div>
        <Button type="submit" variant="secondary" loading={save.isPending}>
          {t('edit.saveChanges')}
        </Button>
      </form>

      <div className="border-t border-ink-100 pt-6">
        {v.status === 'REQUESTED' ? (
          <p className="text-sm text-ink-700">{t('validation.waiting')}</p>
        ) : v.status === 'VALIDATED' ? (
          <p className="text-sm font-semibold text-olive-700">{t('validation.validatedOwner')}</p>
        ) : (
          <>
            <Button disabled={!v.can_request} loading={ask.isPending} onClick={() => ask.mutate()}>
              {t('validation.requestButton')}
            </Button>
            {!v.can_request ? (
              <p className="mt-2 text-sm text-ink-500">{t('validation.requestHint')}</p>
            ) : null}
          </>
        )}
      </div>
    </div>
  )
}
