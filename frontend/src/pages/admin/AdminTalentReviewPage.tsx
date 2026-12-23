import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowRight,
  Check,
  MessageCircle,
  Download,
  ExternalLink,
  PauseCircle,
  PlayCircle,
  UserRound,
  X,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import type { z } from 'zod'

import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { Dialog, DialogClose, DialogContent } from '@/components/ui/Dialog'
import { Field } from '@/components/ui/Field'
import { Textarea } from '@/components/ui/Input'
import { ErrorState, InlineSpinner } from '@/components/ui/States'
import { useToast } from '@/components/ui/Toast'
import { DeleteForeverButton } from '@/features/admin/DeleteForeverButton'
import { ImagePreviewDialog } from '@/features/admin/ImagePreviewDialog'
import { openPrivateFile, type PreviewImage } from '@/features/admin/openPrivateFile'
import { useStaffCan } from '@/features/admin/staffAccess'
import { IssueCredentialsCard } from '@/features/admin/IssueCredentialsCard'
import { OwnerIdentityCard } from '@/features/admin/OwnerIdentityCard'
import { OwnerWhatsappButton } from '@/features/admin/OwnerWhatsappButton'
import { ConvertToShopCard } from '@/features/admin/ConvertToShopCard'
import { AdminPlaceCard } from '@/features/admin/AdminPlaceCard'
import { TalentSkillCard } from '@/features/admin/TalentSkillCard'
import { StatusBadge } from '@/features/businesses/StatusBadge'
import { EMPLOYMENT_TYPE_KEYS, PROFICIENCY_KEYS, WORK_MODE_KEYS } from '@/features/talent/labels'
import { useI18n, type TranslationKey } from '@/i18n'
import { ApiError } from '@/services/api/client'
import { adminApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import type { AdminTalent } from '@/types/api'
import { formatDate, STATUS_KEYS, whatsappHref } from '@/utils/format'
import { rejectSchema } from '@/utils/validation'

type RejectValues = z.infer<ReturnType<typeof rejectSchema>>

/** The owner's candidate choices on the admin payload (not yet on the
 * shared `OwnerTalent` type). */
type CandidateOwn = AdminTalent & {
  photo_hidden?: boolean
  cv_public?: boolean
  team_message?: string | null
}

/** A dated history entry as one line, e.g. "2014 - present". */
function years(start: string | null, end: string | null, current: boolean, present: string) {
  const from = start ? start.slice(0, 4) : ''
  const to = current ? present : end ? end.slice(0, 4) : ''
  return from || to ? `${from} - ${to}` : ''
}

function candidateLines(data: CandidateOwn, present: string) {
  const join = (parts: (string | null | undefined)[]) => parts.filter(Boolean).join(' · ')
  const experiences = (data.experiences ?? []).map((entry) =>
    [
      join([entry.title, entry.employer, entry.town]),
      years(entry.start_date, entry.end_date, entry.is_current, present),
      entry.description,
    ]
      .filter(Boolean)
      .join('\n'),
  )
  const education = (data.education ?? []).map((entry) =>
    join([entry.degree, entry.field, entry.institution, entry.graduation_year?.toString()]),
  )
  const courses = (data.courses ?? []).map((course) =>
    join([course.name, course.issuer, course.year?.toString()]),
  )
  return {
    experiences: experiences.length ? experiences.join('\n\n') : null,
    education: education.length ? education.join('\n') : null,
    courses: courses.length ? courses.join('\n') : null,
  }
}
type ConfirmAction = 'approve' | 'reject' | 'suspend' | 'reactivate' | null

export function AdminTalentReviewPage() {
  const { id = '' } = useParams()
  const canModerate = useStaffCan('moderate')
  const canDocuments = useStaffCan('documents')
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const { t, locale } = useI18n()
  const [confirming, setConfirming] = useState<ConfirmAction>(null)
  const schema = useMemo(() => rejectSchema(t), [t])

  const talent = useQuery({
    queryKey: queryKeys.adminTalent(id),
    queryFn: () => adminApi.getTalent(id),
    enabled: id.length > 0,
  })

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.adminTalent(id) })
    void queryClient.invalidateQueries({ queryKey: ['admin'] })
  }

  // The same as the shop page: an image opens in a popup with a download
  // button, a PDF in a new tab (the owners' request, 14 Nov 2026).
  const [preview, setPreview] = useState<PreviewImage | null>(null)
  const saveBlob = (file: { blob: Blob; filename: string | null }) =>
    openPrivateFile(file, setPreview, file.filename ?? talent.data?.display_name ?? '')

  const onDownloadError = (error: unknown) =>
    toast.error(
      t('admin.downloadDocumentFailed'),
      error instanceof ApiError ? error.message : undefined,
    )

  const downloadDocument = useMutation({
    mutationFn: () => adminApi.downloadVerificationDocument(talent.data?.owner_id ?? ''),
    onSuccess: saveBlob,
    onError: onDownloadError,
  })

  const downloadDocumentBack = useMutation({
    mutationFn: () => adminApi.downloadVerificationDocumentBack(talent.data?.owner_id ?? ''),
    onSuccess: saveBlob,
    onError: onDownloadError,
  })

  const cvVisibility = useMutation({
    mutationFn: (cv_public: boolean) => adminApi.setTalentCvVisibility(id, cv_public),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.adminTalent(id) }),
    onError: (error) =>
      toast.error(t('edit.saveFailed'), error instanceof ApiError ? error.message : undefined),
  })
  const downloadCv = useMutation({
    mutationFn: () => adminApi.downloadCvDocument(talent.data?.owner_id ?? ''),
    onSuccess: saveBlob,
    onError: onDownloadError,
  })

  const act = useMutation({
    mutationFn: ({ action, reason }: { action: Exclude<ConfirmAction, null>; reason?: string }) => {
      switch (action) {
        case 'approve':
          return adminApi.approveTalent(id)
        case 'reject':
          return adminApi.rejectTalent(id, reason ?? '')
        case 'suspend':
          return adminApi.suspendTalent(id, reason)
        case 'reactivate':
          return adminApi.reactivateTalent(id)
      }
    },
    onSuccess: (result) => {
      invalidate()
      setConfirming(null)
      toast.success(t('admin.statusUpdated', { status: t(STATUS_KEYS[result.status]) }))
    },
    onError: (error) =>
      toast.error(t('admin.actionFailed'), error instanceof ApiError ? error.message : undefined),
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<RejectValues>({ resolver: zodResolver(schema) })

  if (talent.isLoading) return <InlineSpinner />
  if (talent.isError || !talent.data) {
    return <ErrorState error={talent.error} onRetry={() => void talent.refetch()} />
  }

  const data = talent.data
  const own = data as CandidateOwn
  const isCandidate = data.kind === 'JOB_SEEKER'
  const lines = candidateLines(own, t('adminCandidate.present'))
  // A reply to the team message, from the reviewer's own WhatsApp.
  const replyHref = whatsappHref(data.whatsapp ?? data.phone ?? data.owner_phone)

  // A single Detail row rather than a chip list — the review page is a dense
  // read-through, and every other field here is one label + one value.
  const languages =
    data && data.languages.length > 0
      ? data.languages
          .map((language) => `${language.name} — ${t(PROFICIENCY_KEYS[language.proficiency])}`)
          .join('\n')
      : null

  return (
    <div className="space-y-6">
      <Link
        to="/admin/talent"
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-500 hover:text-brand-700"
      >
        <ArrowRight className="h-4 w-4" aria-hidden="true" />
        {t('admin.backToTalent')}
      </Link>

      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-sand-100 text-sand-500">
            {data.photo_url ? (
              <img src={data.photo_url} alt="" className="h-full w-full object-cover" />
            ) : (
              <UserRound className="h-8 w-8" aria-hidden="true" />
            )}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl">{data.display_name}</h1>
              <StatusBadge status={data.status} />
              {/* Which directory approval publishes it in. */}
              <span className="rounded-full bg-sand-100 px-3 py-1 text-sm font-semibold text-ink-700">
                {t(data.kind === 'JOB_SEEKER' ? 'nav.jobs' : 'nav.services')}
              </span>
            </div>
            <p className="mt-1 text-sm text-ink-500">
              {t('admin.submittedAt', { date: formatDate(data.submitted_at, locale) })}
            </p>
          </div>
        </div>

        {data.status === 'APPROVED' ? (
          <Button asChild variant="outline" size="sm">
            <Link to={`/talent/${encodeURIComponent(data.slug)}`}>
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              {t('dashboard.publicPage')}
            </Link>
          </Button>
        ) : null}
      </header>

      {/* The candidate's private note to the team, first: it is often a
          question someone is waiting on (the owners' ticket, 31 Oct 2026). */}
      {isCandidate && own.team_message ? (
        <Card className="border-brand-300 bg-brand-50">
          <CardBody className="space-y-3">
            <p className="font-bold text-brand-900">{t('adminCandidate.teamMessageTitle')}</p>
            <p className="whitespace-pre-line text-ink-900" dir="auto">
              {own.team_message}
            </p>
            {replyHref ? (
              <Button asChild size="sm">
                <a href={replyHref} target="_blank" rel="noreferrer">
                  <MessageCircle className="h-4 w-4" aria-hidden="true" />
                  {t('adminCandidate.replyWhatsapp')}
                </a>
              </Button>
            ) : null}
          </CardBody>
        </Card>
      ) : null}

      {/* Decision bar, pinned near the top: the admin's job on this page. */}
      <Card className="border-clay-200 bg-clay-50/40">
        <CardBody className="flex flex-wrap gap-3">
          {canModerate && data.status === 'PENDING_REVIEW' ? (
            <>
              <Button size="lg" onClick={() => setConfirming('approve')}>
                <Check className="h-5 w-5" aria-hidden="true" />
                {t('admin.approve')}
              </Button>
              <Button
                size="lg"
                variant="danger"
                onClick={() => {
                  reset()
                  setConfirming('reject')
                }}
              >
                <X className="h-5 w-5" aria-hidden="true" />
                {t('admin.reject')}
              </Button>
            </>
          ) : null}

          {canModerate && data.status === 'APPROVED' ? (
            <Button size="lg" variant="outline" onClick={() => setConfirming('suspend')}>
              <PauseCircle className="h-5 w-5" aria-hidden="true" />
              {t(isCandidate ? 'adminCandidate.suspend' : 'admin.suspend')}
            </Button>
          ) : null}

          {canModerate && data.status === 'SUSPENDED' ? (
            <Button size="lg" onClick={() => setConfirming('reactivate')}>
              <PlayCircle className="h-5 w-5" aria-hidden="true" />
              {t('admin.reactivate')}
            </Button>
          ) : null}

          <div className="ms-auto">
            <DeleteForeverButton
              description={t('admin.deleteTalentBody', { name: data.display_name })}
              onDelete={() => adminApi.deleteTalent(data.id)}
              needs="deleteListing"
              onDeleted={() => navigate('/admin/talent')}
            />
          </div>

          {data.status === 'DRAFT' || data.status === 'REJECTED' ? (
            <p className="text-ink-500">
              {data.status === 'DRAFT' ? t('admin.draftNotice') : t('admin.rejectedNotice')}
            </p>
          ) : null}
        </CardBody>
      </Card>

      {data.rejection_reason ? (
        <Card className="border-clay-200">
          <CardBody>
            <p className="font-semibold text-clay-900">{t('admin.rejectionReasonTitle')}</p>
            <p className="mt-1 text-clay-700">{data.rejection_reason}</p>
          </CardBody>
        </Card>
      ) : null}

      {canModerate ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <TalentSkillCard profile={data} />
          <ConvertToShopCard profileId={data.id} />
          <AdminPlaceCard
            key={`${data.location?.id}-${data.latitude}-${data.longitude}`}
            locationId={data.location?.id ?? null}
            latitude={data.latitude}
            longitude={data.longitude}
            onSave={(place) => adminApi.setTalentPlace(data.id, place)}
            onSaved={() =>
              void queryClient.invalidateQueries({ queryKey: queryKeys.adminTalent(data.id) })
            }
          />
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <h2 className="font-bold">
                {t(isCandidate ? 'adminCandidate.infoTitle' : 'admin.infoTitle')}
              </h2>
            </CardHeader>
            <CardBody className="space-y-3">
              {isCandidate ? (
                <>
                  <Detail labelKey="adminCandidate.desiredTitle" value={data.desired_title ?? null} />
                  <Detail
                    labelKey="adminCandidate.availability"
                    value={
                      data.availability
                        ? t(`candidateForm.availability.${data.availability}`)
                        : null
                    }
                  />
                  <Detail
                    labelKey="adminCandidate.workTypes"
                    value={
                      (data.work_types ?? [])
                        .map((type) => t(`candidateForm.workType.${type}`))
                        .join(' · ') || null
                    }
                  />
                  <Detail
                    labelKey="adminCandidate.workAreas"
                    value={(data.work_areas ?? []).map((area) => area.name_ar).join(' · ') || null}
                  />
                  <Detail
                    labelKey="adminCandidate.educationLevel"
                    value={
                      data.education_level
                        ? t(`candidateForm.educationLevel.${data.education_level}`)
                        : null
                    }
                  />
                  <Detail labelKey="adminCandidate.experiences" value={lines.experiences} />
                  <Detail labelKey="adminCandidate.education" value={lines.education} />
                  <Detail labelKey="adminCandidate.courses" value={lines.courses} />
                  <Detail
                    labelKey="adminCandidate.photoHidden"
                    value={t(own.photo_hidden ? 'adminCandidate.yes' : 'adminCandidate.no')}
                  />
                  <Detail
                    labelKey="adminCandidate.cvPublic"
                    value={t(own.cv_public === false ? 'adminCandidate.no' : 'adminCandidate.yes')}
                  />
                </>
              ) : null}
              <Detail labelKey="admin.fieldBio" value={data.bio} />
              <Detail
                labelKey="admin.fieldSkill"
                value={data.custom_skill_text ?? data.skill?.name_ar ?? null}
              />
              <Detail labelKey="admin.fieldLocation" value={data.location?.name_ar ?? null} />
              <Detail
                labelKey="admin.fieldYearsExperience"
                value={data.years_experience !== null ? String(data.years_experience) : null}
                ltr
              />
              <Detail labelKey="admin.fieldPhone" value={data.phone} ltr />
              <Detail labelKey="admin.fieldWhatsapp" value={data.whatsapp} ltr />
              <Detail labelKey="admin.fieldEmail" value={data.email} ltr />
              <Detail labelKey="admin.fieldWebsite" value={data.website} ltr />
              <Detail labelKey="talent.degreeLabel" value={data.highest_degree} />
              <Detail labelKey="talent.specializationLabel" value={data.specialization} />
              <Detail labelKey="talent.universityLabel" value={data.university} />
              <Detail
                labelKey="talent.educationYearsLabel"
                value={data.education_years !== null ? String(data.education_years) : null}
                ltr
              />
              <Detail
                labelKey="talent.graduationDateLabel"
                value={data.graduation_date ? formatDate(data.graduation_date, locale) : null}
              />
              <Detail labelKey="talent.studyFocusLabel" value={data.study_focus} />
              <Detail labelKey="talent.experienceLabel" value={data.experience} />
              <Detail labelKey="talent.professionalTrainingLabel" value={data.professional_training} />
              <Detail labelKey="talent.skillsLabel" value={data.skills_text} />
              <Detail labelKey="talent.servicesLabel" value={data.services_offered} />
              <Detail labelKey="talent.hobbiesLabel" value={data.hobbies} />
              <Detail
                labelKey="talent.employmentTypeLabel"
                value={data.employment_type ? t(EMPLOYMENT_TYPE_KEYS[data.employment_type]) : null}
              />
              <Detail
                labelKey="talent.workModeLabel"
                value={data.work_mode ? t(WORK_MODE_KEYS[data.work_mode]) : null}
              />
              <Detail
                labelKey="talent.remoteCapableLabel"
                value={data.remote_capable ? t('talent.remoteCapableValue') : null}
              />
              <Detail labelKey="talent.languagesLabel" value={languages} />
            </CardBody>
          </Card>

          {data.images.length > 0 ? (
            <Card>
              <CardHeader>
                <h2 className="font-bold">
                  {t('admin.portfolioTitle', { count: data.images.length })}
                </h2>
              </CardHeader>
              <CardBody>
                <div className="grid grid-cols-3 gap-2">
                  {data.images.map((image) => (
                    <a key={image.id} href={image.url} target="_blank" rel="noopener noreferrer">
                      <img src={image.url} alt="" className="h-24 w-full rounded-lg object-cover" />
                    </a>
                  ))}
                </div>
              </CardBody>
            </Card>
          ) : null}
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <h2 className="font-bold">{t('admin.accountTitle')}</h2>
            </CardHeader>
            <CardBody className="space-y-3">
              <Detail labelKey="admin.ownerName" value={data.owner_display_name ?? data.owner_identity?.full_name ?? null} />
              <Detail labelKey="admin.ownerAccount" value={data.owner_phone} ltr />
              <Detail labelKey="admin.ownerPersonalPhone" value={data.owner_personal_phone} ltr />
              <OwnerWhatsappButton phone={data.owner_phone} />
              <p className="text-xs text-ink-300">{t('admin.ownerPrivacyNote')}</p>
              {canDocuments && data.owner_has_verification_document ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  loading={downloadDocument.isPending}
                  onClick={() => downloadDocument.mutate()}
                >
                  <Download className="h-4 w-4" aria-hidden="true" />
                  {t('admin.downloadDocument')}
                </Button>
              ) : (
                <p className="text-sm text-ink-500">{t('admin.noDocument')}</p>
              )}

              {/* The reverse carries the place of registration, which is one
                  of the fields above it. Offered separately because it is a
                  separate file, and a reviewer checking a name against a card
                  needs the side that has it. */}
              {canDocuments && data.owner_has_verification_document_back ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  loading={downloadDocumentBack.isPending}
                  onClick={() => downloadDocumentBack.mutate()}
                >
                  <Download className="h-4 w-4" aria-hidden="true" />
                  {t('admin.downloadDocumentBack')}
                </Button>
              ) : (
                <p className="text-sm text-ink-500">{t('admin.noDocumentBack')}</p>
              )}

              {canDocuments && data.owner_has_cv_document ? (
                <>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    loading={downloadCv.isPending}
                    onClick={() => downloadCv.mutate()}
                  >
                    <Download className="h-4 w-4" aria-hidden="true" />
                    {t('admin.downloadCv')}
                  </Button>
                  {/* On the holder's word: shows or hides it on the public
                      page (23 Dec 2026). */}
                  {canModerate ? (
                    <label className="flex items-center gap-2 text-sm text-ink-700">
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-brand-600"
                        checked={own.cv_public !== false}
                        disabled={cvVisibility.isPending}
                        onChange={(event) => cvVisibility.mutate(event.target.checked)}
                      />
                      {t('adminCandidate.cvPublic')}
                    </label>
                  ) : null}
                </>
              ) : (
                <p className="text-sm text-ink-500">{t('admin.noCv')}</p>
              )}
            </CardBody>
          </Card>

          {/* Right where the approve button is, because handing over the
              login is the next thing that has to happen for an applicant who
              has no other way in. Still a separate press: see the card. */}
          <IssueCredentialsCard
            userId={data.owner_id}
            phoneNumber={data.owner_phone}
            status={data.status}
            rejectionReason={data.rejection_reason}
          />

          <OwnerIdentityCard identity={data.owner_identity} />

          <Card>
            <CardHeader>
              <h2 className="font-bold">{t('admin.historyTitle')}</h2>
            </CardHeader>
            <CardBody>
              {data.moderation_actions.length === 0 ? (
                <p className="text-sm text-ink-500">{t('admin.historyEmpty')}</p>
              ) : (
                <ol className="space-y-3">
                  {data.moderation_actions.map((action) => (
                    <li key={action.id} className="border-s-2 border-ink-100 ps-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge className="bg-sand-100 text-brand-700">
                          {t(STATUS_KEYS[action.to_status])}
                        </Badge>
                        <span className="text-xs text-ink-300">
                          {formatDate(action.created_at, locale)}
                        </span>
                        {action.actor_name ? (
                          <span className="text-xs font-semibold text-ink-500" dir="auto">
                            {t('admin.byStaff', { name: action.actor_name })}
                          </span>
                        ) : null}
                      </div>
                      {action.reason ? (
                        <p className="mt-1 text-sm text-ink-500">{action.reason}</p>
                      ) : null}
                    </li>
                  ))}
                </ol>
              )}
            </CardBody>
          </Card>
        </div>
      </div>

      <Dialog open={confirming !== null} onOpenChange={(open) => !open && setConfirming(null)}>
        {confirming === 'reject' ? (
          <DialogContent
            title={t('admin.confirmRejectTitle')}
            description={t('admin.confirmRejectBody', { name: data.display_name })}
          >
            <form
              onSubmit={handleSubmit(({ reason }) => act.mutate({ action: 'reject', reason }))}
              className="space-y-4"
              noValidate
            >
              <Field label={t('admin.rejectReasonLabel')} required error={errors.reason?.message}>
                {(props) => (
                  <Textarea
                    {...props}
                    {...register('reason')}
                    rows={4}
                    placeholder={t('admin.rejectReasonPlaceholder')}
                    invalid={Boolean(errors.reason)}
                    autoFocus
                  />
                )}
              </Field>
              <div className="flex gap-3">
                <Button type="submit" variant="danger" block loading={act.isPending}>
                  {t('admin.confirmReject')}
                </Button>
                <DialogClose asChild>
                  <Button type="button" variant="outline" block>
                    {t('common.cancel')}
                  </Button>
                </DialogClose>
              </div>
            </form>
          </DialogContent>
        ) : confirming !== null ? (
          <DialogContent
            title={
              confirming === 'approve'
                ? t('admin.confirmApproveTitle')
                : confirming === 'suspend'
                  ? t(isCandidate ? 'adminCandidate.confirmSuspendTitle' : 'admin.confirmSuspendTitle')
                  : t('admin.confirmReactivateTitle')
            }
            description={
              confirming === 'approve'
                ? t('admin.confirmApproveBody', { name: data.display_name })
                : confirming === 'suspend'
                  ? t('admin.confirmSuspendBody', { name: data.display_name })
                  : t('admin.confirmReactivateBody', { name: data.display_name })
            }
          >
            <div className="flex gap-3">
              <Button
                block
                variant={confirming === 'suspend' ? 'danger' : 'primary'}
                loading={act.isPending}
                onClick={() => act.mutate({ action: confirming })}
              >
                {t('common.confirm')}
              </Button>
              <DialogClose asChild>
                <Button variant="outline" block>
                  {t('common.cancel')}
                </Button>
              </DialogClose>
            </div>
          </DialogContent>
        ) : null}
      </Dialog>

      <ImagePreviewDialog image={preview} onClose={() => setPreview(null)} />
    </div>
  )
}

function Detail({
  labelKey,
  value,
  ltr,
}: {
  labelKey: TranslationKey
  value: string | null
  ltr?: boolean
}) {
  const { t } = useI18n()
  // A row per field, the label bold and a rule beneath, side by side from
  // sm up, so a reviewer scanning a long application can tell where one
  // answer ends and the next label starts (the owners' request).
  return (
    <div className="grid gap-1 border-b border-ink-100 pb-3 last:border-b-0 last:pb-0 sm:grid-cols-[minmax(0,13rem)_1fr] sm:gap-4">
      <p className="text-sm font-bold text-ink-900">{t(labelKey)}</p>
      <p className={`whitespace-pre-line ${value ? 'text-ink-900' : 'text-ink-300'}`}>
        {value && ltr ? (
          <span dir="ltr" className="ltr-nums">
            {value}
          </span>
        ) : (
          value || t('common.notSet')
        )}
      </p>
    </div>
  )
}
