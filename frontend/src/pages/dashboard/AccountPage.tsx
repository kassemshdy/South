import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  FileCheck2,
  FileText,
  ImagePlus,
  KeyRound,
  Loader2,
  ShieldCheck,
  Upload,
  UserRound,
} from 'lucide-react'
import { useRef, type ReactNode } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { Field } from '@/components/ui/Field'
import { Input } from '@/components/ui/Input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/Select'
import { InlineSpinner } from '@/components/ui/States'
import { useToast } from '@/components/ui/Toast'
import { DeleteAccountCard } from '@/features/account/DeleteAccountCard'
import { useAuth } from '@/features/auth/AuthContext'
import {
  GENDERS,
  GENDER_KEYS,
  MARITAL_STATUSES,
  MARITAL_STATUS_KEYS,
} from '@/features/identity/labels'
import { useSeo } from '@/hooks/useSeo'
import { useI18n, useT, type TranslationKey } from '@/i18n'
import { useApplyServerFieldErrors } from '@/utils/serverFieldErrors'
import { ApiError } from '@/services/api/client'
import { authApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import type { User, VerificationDocument } from '@/types/api'
import { formatDate } from '@/utils/format'
import { accountSchema, type AccountValues } from '@/utils/validation'

const ACCEPTED_DOCUMENT_TYPES = 'application/pdf,image/jpeg,image/png'
const MAX_DOCUMENT_BYTES = 10 * 1024 * 1024

/**
 * Private account details — a separate page from any one business, since a
 * personal phone number and identity document belong to the owner, not to a
 * single listing.
 */
export function AccountPage() {
  const { user, refresh } = useAuth()
  const t = useT()
  useSeo({ title: t('account.seoTitle'), noIndex: true })

  if (!user) return <InlineSpinner />

  return (
    <div className="container-page max-w-2xl py-10">
      <header className="mb-8">
        <h1 className="text-3xl">{t('account.heading')}</h1>
        <p className="mt-2 text-ink-500">{t('account.subtitle')}</p>
      </header>

      <div className="space-y-6">
        <ProfileCard user={user} onSaved={refresh} />
        <PhotoCard user={user} onSaved={refresh} />
        <DocumentCard
          icon={<ShieldCheck className="h-5 w-5 text-brand-700" aria-hidden="true" />}
          titleKey="account.documentFrontTitle"
          hintKey="account.documentHint"
          noteKey="register.documentAlternative"
          queryKey={queryKeys.myVerificationDocument}
          read={authApi.getVerificationDocument}
          upload={authApi.uploadVerificationDocument}
        />
        {/* The reverse carries the place of registration, which the
            reviewer checks the identity fields above against. Its own card
            because it is its own file, replaceable without touching the
            front. */}
        <DocumentCard
          icon={<ShieldCheck className="h-5 w-5 text-brand-700" aria-hidden="true" />}
          titleKey="account.documentBackTitle"
          hintKey="account.documentBackHint"
          queryKey={queryKeys.myVerificationDocumentBack}
          read={authApi.getVerificationDocumentBack}
          upload={authApi.uploadVerificationDocumentBack}
        />
        <DocumentCard
          icon={<FileText className="h-5 w-5 text-brand-700" aria-hidden="true" />}
          titleKey="account.cvTitle"
          hintKey="account.cvHint"
          queryKey={queryKeys.myCvDocument}
          read={authApi.getCvDocument}
          upload={authApi.uploadCvDocument}
        />
        <PasswordCard />
        {/* Not for an administrator: the server refuses, since losing the
            last one would lock the owners out of moderation. */}
        {user.role === 'ADMIN' ? null : <DeleteAccountCard />}
      </div>
    </div>
  )
}

export function ProfileCard({ user, onSaved }: { user: User; onSaved: () => Promise<void> }) {
  const t = useT()
  const toast = useToast()
  const schema = accountSchema(t)

  const {
    register,
    handleSubmit,
    control,
    setError,
    getValues,
    watch,
    formState: { errors },
  } = useForm<AccountValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      display_name: user.display_name ?? '',
      personal_phone_number: user.personal_phone_number ?? '',
      full_name: user.full_name ?? '',
      birth_year: user.birth_year !== null ? String(user.birth_year) : '',
      gender: user.gender ?? '',
      marital_status: user.marital_status ?? '',
      registration_place: user.registration_place ?? '',
      residence_place: user.residence_place ?? '',
      is_displaced: user.is_displaced === null ? '' : user.is_displaced ? 'yes' : 'no',
      pre_displacement_place: user.pre_displacement_place ?? '',
      show_displacement: user.show_displacement ?? false,
    },
  })

  const save = useMutation({
    mutationFn: (values: AccountValues) =>
      authApi.updateProfile({
        display_name: values.display_name || null,
        personal_phone_number: values.personal_phone_number || null,
        full_name: values.full_name || null,
        birth_year: values.birth_year ? Number(values.birth_year) : null,
        gender: values.gender || null,
        marital_status: values.marital_status || null,
        registration_place: values.registration_place || null,
        residence_place: values.residence_place || null,
        is_displaced: values.is_displaced === '' ? null : values.is_displaced === 'yes',
        // Cleared rather than kept when the answer is no longer yes, so the
        // team never reads a "before" for someone who was not displaced.
        pre_displacement_place:
          values.is_displaced === 'yes' ? values.pre_displacement_place || null : null,
        show_displacement: values.is_displaced === 'yes' && values.show_displacement,
      }),
    onSuccess: async () => {
      await onSaved()
      toast.success(t('account.profileSaved'))
    },
    onError: (error) =>
      toast.error(t('account.profileSaveFailed'), error instanceof ApiError ? error.message : undefined),
  })

  // A 422 here is the identity block: eight fields, and the envelope alone
  // ("check the fields below") named none of them.
  useApplyServerFieldErrors(save.error, setError, getValues)

  const submit = handleSubmit((values) => save.mutate(values))

  return (
    <Card>
      <CardHeader>
        <h2 className="font-bold">{t('account.profileTitle')}</h2>
      </CardHeader>
      <CardBody>
        <form onSubmit={submit} className="space-y-5" noValidate>
          <Field
            label={t('account.displayNameLabel')}
            error={errors.display_name?.message}
            hint={t('account.displayNameHint')}
          >
            {(props) => (
              <Input
                {...props}
                {...register('display_name')}
                autoComplete="name"
                invalid={Boolean(errors.display_name)}
              />
            )}
          </Field>
          <Field
            label={t('account.personalPhoneLabel')}
            error={errors.personal_phone_number?.message}
            hint={t('account.personalPhoneHint')}
          >
            {(props) => (
              <Input
                {...props}
                {...register('personal_phone_number')}
                type="tel"
                dir="ltr"
                className="ltr-nums"
                placeholder="03123456"
                invalid={Boolean(errors.personal_phone_number)}
              />
            )}
          </Field>

          {/* Identity: one copy per account, shared by every listing it owns
              and shown to no visitor. */}
          <fieldset className="space-y-5 border-t border-ink-100 pt-5">
            <legend className="sr-only">{t('account.identityTitle')}</legend>
            <div>
              <h3 className="font-bold">{t('account.identityTitle')}</h3>
              <p className="mt-1 text-sm text-ink-500">{t('account.identityHint')}</p>
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <Field label={t('account.fullNameLabel')} error={errors.full_name?.message}>
                {(props) => (
                  <Input
                    {...props}
                    {...register('full_name')}
                    invalid={Boolean(errors.full_name)}
                  />
                )}
              </Field>

              <Field
                label={t('account.birthYearLabel')}
                error={errors.birth_year?.message}
                hint={t('account.birthYearHint')}
              >
                {(props) => (
                  <Input
                    {...props}
                    {...register('birth_year')}
                    inputMode="numeric"
                    dir="ltr"
                    placeholder="1994"
                    className="ltr-nums"
                    invalid={Boolean(errors.birth_year)}
                  />
                )}
              </Field>
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <Field label={t('account.genderLabel')}>
                {(props) => (
                  <Controller
                    control={control}
                    name="gender"
                    render={({ field }) => (
                      <Select value={field.value || ''} onValueChange={field.onChange}>
                        <SelectTrigger id={props.id}>
                          <SelectValue placeholder={t('account.notSpecified')} />
                        </SelectTrigger>
                        <SelectContent>
                          {GENDERS.map((value) => (
                            <SelectItem key={value} value={value}>
                              {t(GENDER_KEYS[value])}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    )}
                  />
                )}
              </Field>

              <Field label={t('account.maritalStatusLabel')}>
                {(props) => (
                  <Controller
                    control={control}
                    name="marital_status"
                    render={({ field }) => (
                      <Select value={field.value || ''} onValueChange={field.onChange}>
                        <SelectTrigger id={props.id}>
                          <SelectValue placeholder={t('account.notSpecified')} />
                        </SelectTrigger>
                        <SelectContent>
                          {MARITAL_STATUSES.map((value) => (
                            <SelectItem key={value} value={value}>
                              {t(MARITAL_STATUS_KEYS[value])}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    )}
                  />
                )}
              </Field>
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <Field
                label={t('account.registrationPlaceLabel')}
                error={errors.registration_place?.message}
              >
                {(props) => <Input {...props} {...register('registration_place')} />}
              </Field>
              <Field
                label={t('account.residencePlaceLabel')}
                error={errors.residence_place?.message}
              >
                {(props) => <Input {...props} {...register('residence_place')} />}
              </Field>
            </div>

            <Field label={t('account.displacedLabel')}>
              {(props) => (
                <Controller
                  control={control}
                  name="is_displaced"
                  render={({ field }) => (
                    <Select value={field.value || ''} onValueChange={field.onChange}>
                      <SelectTrigger id={props.id}>
                        <SelectValue placeholder={t('account.notSpecified')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="yes">{t('common.yes')}</SelectItem>
                        <SelectItem value="no">{t('common.no')}</SelectItem>
                      </SelectContent>
                    </Select>
                  )}
                />
              )}
            </Field>

            {watch('is_displaced') === 'yes' ? (
              <Field
                label={t('account.preDisplacementPlaceLabel')}
                error={errors.pre_displacement_place?.message}
              >
                {(props) => <Input {...props} {...register('pre_displacement_place')} />}
              </Field>
            ) : null}

            {/* The holder's own choice, and the only way any of this block
                reaches a visitor: off unless ticked, and the server shows
                nothing without a place to show. */}
            {watch('is_displaced') === 'yes' ? (
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-ink-100 bg-sand-50/60 p-3">
                <input
                  type="checkbox"
                  {...register('show_displacement')}
                  className="mt-1 h-4 w-4 accent-brand-700"
                />
                <span>
                  <span className="font-semibold text-ink-900">
                    {t('account.showDisplacementLabel')}
                  </span>
                  <span className="mt-0.5 block text-sm text-ink-500">
                    {t('account.showDisplacementHint')}
                  </span>
                </span>
              </label>
            ) : null}
          </fieldset>

          <Button type="submit" loading={save.isPending}>
            {t('account.saveProfile')}
          </Button>
        </form>
      </CardBody>
    </Card>
  )
}

/**
 * The account holder's own photo.
 *
 * Beside the identity fields rather than on any listing, because that is what
 * it is: one account owns one face however many shops it has, and a person
 * who opens a second business should not be asked for it twice.
 *
 * **Not published.** A talent profile's photo is public — there the person is
 * the service being offered — but a shop owner's is shown only to a reviewer
 * checking that an application is a real person from the South. That is
 * enforced by the API keeping it out of every public schema, which
 * `backend/tests/test_identity.py` pins; the note under the picture is so the
 * person uploading it knows.
 */
export function PhotoCard({ user, onSaved }: { user: User; onSaved: () => Promise<void> }) {
  const t = useT()
  const toast = useToast()
  const inputRef = useRef<HTMLInputElement>(null)

  const upload = useMutation({
    mutationFn: (file: File) => authApi.uploadPhoto(file),
    onSuccess: async () => {
      toast.success(t('account.photoSaved'))
      await onSaved()
    },
    onError: (error) =>
      toast.error(t('account.photoFailed'), error instanceof ApiError ? error.message : undefined),
  })

  const remove = useMutation({
    mutationFn: () => authApi.deletePhoto(),
    onSuccess: async () => {
      toast.success(t('account.photoRemoved'))
      await onSaved()
    },
    onError: (error) =>
      toast.error(t('account.photoFailed'), error instanceof ApiError ? error.message : undefined),
  })

  const busy = upload.isPending || remove.isPending

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <UserRound className="h-5 w-5 text-brand-700" aria-hidden="true" />
          <h2 className="font-bold">{t('account.photoTitle')}</h2>
        </div>
      </CardHeader>
      <CardBody className="space-y-4">
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={busy}
            className="h-24 w-24 shrink-0 overflow-hidden rounded-2xl border-2 border-dashed border-ink-100 bg-sand-50 disabled:opacity-60"
            aria-label={t('account.photoChoose')}
          >
            {user.photo_url ? (
              <img src={user.photo_url} alt="" className="h-full w-full object-cover" />
            ) : (
              <span className="flex h-full items-center justify-center text-ink-300">
                {busy ? (
                  <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
                ) : (
                  <ImagePlus className="h-6 w-6" aria-hidden="true" />
                )}
              </span>
            )}
          </button>

          <div className="min-w-0 space-y-2">
            <p className="text-sm text-ink-500">{t('account.photoHint')}</p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                loading={upload.isPending}
                onClick={() => inputRef.current?.click()}
              >
                <Upload className="h-4 w-4" aria-hidden="true" />
                {user.photo_url ? t('account.photoReplace') : t('account.photoChoose')}
              </Button>
              {user.photo_url ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="text-clay-600"
                  loading={remove.isPending}
                  onClick={() => remove.mutate()}
                >
                  {t('common.delete')}
                </Button>
              ) : null}
            </div>
          </div>
        </div>

        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="sr-only"
          disabled={busy}
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) upload.mutate(file)
            event.target.value = ''
          }}
        />

        <p className="rounded-xl bg-sand-100 p-3.5 text-sm text-clay-800">
          {t('account.photoPrivacyNote')}
        </p>
      </CardBody>
    </Card>
  )
}

/**
 * Changing the password voluntarily.
 *
 * A link rather than a form, because the screen it points at is the same one
 * an account with an administrator-issued password is forced through — one
 * implementation, one place to get the "every other session ends" behaviour
 * right.
 */
function PasswordCard() {
  const t = useT()
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-brand-700" aria-hidden="true" />
          <h2 className="font-bold">{t('password.title')}</h2>
        </div>
      </CardHeader>
      <CardBody className="space-y-3">
        <p className="text-sm text-ink-500">{t('account.passwordHint')}</p>
        <Link
          to="/change-password"
          className="inline-flex items-center rounded-xl bg-olive-500 px-4 py-2.5 font-semibold text-white hover:bg-olive-600"
        >
          {t('password.submit')}
        </Link>
      </CardBody>
    </Card>
  )
}

/**
 * One personal document — the ID scan or the CV. Both are uploaded, replaced
 * and stored identically and differ only in copy and endpoint, so they share
 * a card rather than two near-identical ones drifting apart.
 */
export function DocumentCard({
  icon,
  titleKey,
  hintKey,
  noteKey,
  queryKey,
  read,
  upload: uploadFile,
  onUploaded,
}: {
  icon: ReactNode
  titleKey: TranslationKey
  hintKey: TranslationKey
  /** A second line under the hint, in bold (e.g. "any other identity paper will do"). */
  noteKey?: TranslationKey
  queryKey: readonly string[]
  read: () => Promise<VerificationDocument | null>
  upload: (file: File) => Promise<VerificationDocument>
  /** Called after a successful upload, e.g. to refresh a readiness list. */
  onUploaded?: () => void
}) {
  const t = useT()
  const { locale } = useI18n()
  const toast = useToast()
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)

  const documentQuery = useQuery({
    queryKey,
    queryFn: read,
  })

  const upload = useMutation({
    mutationFn: (file: File) => uploadFile(file),
    onSuccess: () => {
      toast.success(t('account.documentUpload'))
      void queryClient.invalidateQueries({ queryKey })
      onUploaded?.()
    },
    onError: (error) =>
      toast.error(t('account.documentUploadFailed'), error instanceof ApiError ? error.message : undefined),
  })

  const handleFile = (file: File | undefined) => {
    if (!file) return
    const acceptedTypes = ACCEPTED_DOCUMENT_TYPES.split(',')
    if (!acceptedTypes.includes(file.type)) {
      toast.error(t('account.badDocumentType'), t('account.badDocumentTypeDescription'))
      return
    }
    if (file.size > MAX_DOCUMENT_BYTES) {
      toast.error(t('account.documentTooLarge'), t('account.documentTooLargeDescription'))
      return
    }
    upload.mutate(file)
  }

  return (
    <Card>
      <CardHeader>
        <h2 className="flex items-center gap-2 font-bold">
          {icon}
          {t(titleKey)}
        </h2>
      </CardHeader>
      <CardBody className="space-y-4">
        <p className="text-sm text-ink-500">{t(hintKey)}</p>
        {noteKey ? <p className="text-sm font-semibold text-ink-700">{t(noteKey)}</p> : null}

        {documentQuery.isLoading ? (
          <InlineSpinner />
        ) : documentQuery.data ? (
          <div className="flex items-center gap-2 rounded-xl bg-sand-100 p-3.5 text-sm text-clay-800">
            <FileCheck2 className="h-5 w-5 shrink-0" aria-hidden="true" />
            {t('account.documentUploaded', { date: formatDate(documentQuery.data.created_at, locale) })}
          </div>
        ) : (
          <p className="rounded-xl border-2 border-dashed border-ink-100 p-4 text-center text-ink-500">
            {t('account.documentNone')}
          </p>
        )}

        <input
          ref={inputRef}
          type="file"
          // Named so a test (or a screen reader) can tell the two cards'
          // inputs apart; both are visually hidden behind their own button.
          aria-label={t(titleKey)}
          accept={ACCEPTED_DOCUMENT_TYPES}
          className="sr-only"
          onChange={(event) => {
            handleFile(event.target.files?.[0])
            event.target.value = ''
          }}
        />
        <Button
          type="button"
          variant="outline"
          disabled={upload.isPending}
          onClick={() => inputRef.current?.click()}
        >
          {upload.isPending ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              {t('account.documentUploading')}
            </>
          ) : (
            <>
              <Upload className="h-4 w-4" aria-hidden="true" />
              {documentQuery.data ? t('account.documentReplace') : t('account.documentUpload')}
            </>
          )}
        </Button>
      </CardBody>
    </Card>
  )
}
