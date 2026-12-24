import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { Textarea } from '@/components/ui/Input'
import { ErrorState, InlineSpinner } from '@/components/ui/States'
import { useToast } from '@/components/ui/Toast'
import { useStaffCan } from '@/features/admin/staffAccess'
import { useT } from '@/i18n'
import { ApiError } from '@/services/api/client'
import { adminApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import type { StoreValidation } from '@/types/api'

import { Checklist, itemHint, itemLabel, ScoreBar } from './Checklist'
import { InfoHint } from './InfoHint'

/** Staff's half of the readiness protocol (24 Dec 2026), on a shop's
 * admin page: judge quality, then validate or return with notes. */
export function AdminValidationCard({ businessId }: { businessId: string }) {
  const t = useT()
  const toast = useToast()
  const queryClient = useQueryClient()
  const canJudge = useStaffCan('moderate')
  const key = queryKeys.adminValidation(businessId)
  const data = useQuery({ queryKey: key, queryFn: () => adminApi.validation(businessId) })
  const [notes, setNotes] = useState('')
  useEffect(() => setNotes(data.data?.staff_notes ?? ''), [data.data?.staff_notes])

  const done = (result: StoreValidation) => {
    queryClient.setQueryData(key, result)
    void queryClient.invalidateQueries({ queryKey: ['admin', 'validations'] })
  }
  const onError = (error: unknown) =>
    toast.error(t('edit.saveFailed'), error instanceof ApiError ? error.message : undefined)
  const judge = useMutation({
    mutationFn: (judged: Record<string, boolean | null>) =>
      adminApi.setValidationChecks(businessId, { judged }),
    onSuccess: done,
    onError,
  })
  const validate = useMutation({
    mutationFn: () => adminApi.validateStore(businessId),
    onSuccess: (result) => {
      done(result)
      toast.success(t('validation.validatedToast'))
    },
    onError,
  })
  const sendBack = useMutation({
    mutationFn: () => adminApi.returnValidation(businessId, notes.trim()),
    onSuccess: done,
    onError,
  })

  return (
    <Card>
      <CardHeader>
        <h2 className="flex items-center gap-2 font-bold">
          <ShieldCheck className="h-5 w-5 text-brand-700" aria-hidden="true" />
          {t('validation.adminHeading')}
        </h2>
      </CardHeader>
      <CardBody className="space-y-5">
        {data.isLoading ? (
          <InlineSpinner />
        ) : data.isError || !data.data ? (
          <ErrorState error={data.error} onRetry={() => void data.refetch()} />
        ) : (
          <>
            <ScoreBar data={data.data} />
            <Checklist items={data.data.items} />
            {canJudge ? (
              <div className="space-y-4 border-t border-ink-100 pt-4">
                <p className="text-sm font-semibold text-ink-700">{t('validation.judgeHeading')}</p>
                {data.data.items
                  .filter((item) => item.source === 'staff')
                  .map((item) => (
                    <div key={item.key} className="flex items-start gap-3 text-sm text-ink-700">
                      <input
                        id={`judge-${item.key}`}
                        type="checkbox"
                        className="mt-0.5 h-4 w-4 shrink-0 accent-brand-600"
                        checked={data.data.judged[item.key] === true}
                        disabled={judge.isPending}
                        onChange={(event) => judge.mutate({ [item.key]: event.target.checked })}
                      />
                      <InfoHint
                        label={<label htmlFor={`judge-${item.key}`}>{t(itemLabel(item.key))}</label>}
                        hint={t(itemHint(item.key))}
                      />
                    </div>
                  ))}
                <Textarea
                  aria-label={t('validation.notesLabel')}
                  placeholder={t('validation.notesLabel')}
                  rows={3}
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                />
                <div className="flex flex-wrap gap-2">
                  <Button
                    disabled={!data.data.can_validate}
                    loading={validate.isPending}
                    onClick={() => validate.mutate()}
                  >
                    {t('validation.validateButton')}
                  </Button>
                  <Button
                    variant="outline"
                    disabled={!notes.trim()}
                    loading={sendBack.isPending}
                    onClick={() => sendBack.mutate()}
                  >
                    {t('validation.returnButton')}
                  </Button>
                </div>
              </div>
            ) : null}
          </>
        )}
      </CardBody>
    </Card>
  )
}
