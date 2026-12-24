import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Field } from '@/components/ui/Field'
import { Input } from '@/components/ui/Input'
import { ErrorState, InlineSpinner } from '@/components/ui/States'
import { useToast } from '@/components/ui/Toast'
import { useT, type TranslationKey } from '@/i18n'
import { ApiError } from '@/services/api/client'
import { ownerApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'

import { Checklist, GROUPS, itemHint, itemLabel, ScoreBar } from './Checklist'
import { InfoHint } from './InfoHint'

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

  const [declared, setDeclared] = useState<Record<string, boolean>>({})
  const [posts, setPosts] = useState('')
  const [views, setViews] = useState('')
  useEffect(() => {
    if (!data.data) return
    setDeclared(data.data.declared)
    setPosts(data.data.posts_per_week?.toString() ?? '')
    setViews(data.data.avg_views?.toString() ?? '')
  }, [data.data])

  const onError = (error: unknown) =>
    toast.error(t('edit.saveFailed'), error instanceof ApiError ? error.message : undefined)
  const save = useMutation({
    mutationFn: () =>
      ownerApi.declareValidation(businessId, {
        declared,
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
        <p className="text-sm text-ink-500">{t('validation.declareHint')}</p>
        {GROUPS.map((group) => {
          const questions = v.items.filter(
            (item) => item.group === group && item.source === 'owner' && item.key in v.declared,
          )
          if (!questions.length) return null
          return (
            <fieldset key={group} className="space-y-2">
              <legend className="mb-1 text-sm font-semibold text-ink-700">
                {t(`validation.group.${group}` as TranslationKey)}
              </legend>
              {questions.map((item) => (
                <div key={item.key} className="flex items-start gap-3 text-sm text-ink-700">
                  <input
                    id={`declare-${item.key}`}
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 shrink-0 accent-brand-600"
                    checked={declared[item.key] ?? false}
                    onChange={(event) =>
                      setDeclared((current) => ({ ...current, [item.key]: event.target.checked }))
                    }
                  />
                  <InfoHint
                    label={<label htmlFor={`declare-${item.key}`}>{t(itemLabel(item.key))}</label>}
                    hint={t(itemHint(item.key))}
                  />
                </div>
              ))}
            </fieldset>
          )
        })}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('validation.postsLabel')} hint={t('validation.hint.posting')}>
            {(props) => (
              <Input {...props} type="number" min={0} max={100} dir="ltr" value={posts} onChange={(event) => setPosts(event.target.value)} />
            )}
          </Field>
          <Field label={t('validation.viewsLabel')} hint={t('validation.hint.avg_views')}>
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
