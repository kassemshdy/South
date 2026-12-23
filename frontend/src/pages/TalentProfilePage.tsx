import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import {
  BadgeCheck,
  ChevronDown,
  Download,
  Globe,
  Mail,
  MapPin,
  MessageCircle,
  Phone,
  Star,
  UserRound,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { Badge } from '@/components/ui/Badge'
import { BackLink } from '@/components/ui/BackLink'
import { Button } from '@/components/ui/Button'
import { DisplacedBadge } from '@/components/ui/DisplacedBadge'
import { Card, CardBody } from '@/components/ui/Card'
import { WorkVideos } from '@/features/talent/WorkVideos'
import { YouTubePlayer } from '@/components/ui/YouTubePlayer'
import { GalleryLightbox } from '@/components/ui/GalleryLightbox'
import { ShareButton } from '@/components/ui/ShareButton'
import { FavouriteButton } from '@/features/favourites/FavouriteButton'
import { Skeleton } from '@/components/ui/Skeleton'
import { ErrorState } from '@/components/ui/States'
import { useSeo } from '@/hooks/useSeo'
import { trackListingView } from '@/services/analytics'
import { useI18n, useT } from '@/i18n'
import { PROFICIENCY_KEYS, WORK_MODE_KEYS } from '@/features/talent/labels'
import { serviceHeadline } from '@/features/talent/TalentCard'
import { FollowLinks } from '@/features/social/FollowLinks'
import { ListingMap } from '@/features/map/ListingMap'
import { googleMapsHref, pinOf } from '@/features/map/types'
import { directoryPath } from '@/features/talent/kind'
import {
  isChipList,
  parseList,
  plainLines,
  textDirection,
  type ParsedList,
} from '@/features/talent/profileText'
import { ServiceRequestForm } from '@/features/talent/ServiceRequestForm'
import { CandidateProfile } from '@/features/talent/candidate/CandidateProfile'
import { TestimonialForm } from '@/features/testimonials/TestimonialForm'
import { TestimonialList } from '@/features/testimonials/TestimonialList'
import { publicTalentApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import type { ContactChannel } from '@/types/api'
import { formatDate, formatOfferPrice, telHref, whatsappHref } from '@/utils/format'

/** Default order, most immediate first; a preference moves one to the front. */
const DEFAULT_CONTACT_ORDER: ContactChannel[] = ['PHONE', 'EMAIL', 'WEBSITE', 'WHATSAPP']

export function TalentProfilePage() {
  const { slug = '' } = useParams()
  const t = useT()
  const { locale } = useI18n()
  // The gallery photo open in the lightbox, if any.
  const [galleryIndex, setGalleryIndex] = useState<number | null>(null)
  // The service a visitor tapped "request" on, written into the request form.
  const [requested, setRequested] = useState<string | null>(null)

  const talent = useQuery({
    queryKey: queryKeys.talent(slug),
    queryFn: () => publicTalentApi.bySlug(slug),
    enabled: slug.length > 0,
  })

  const data = talent.data
  useSeo({
    title: data
      ? data.location
        ? `${data.display_name} — ${data.location.name_ar} | ${t('app.name')}`
        : `${data.display_name} | ${t('app.name')}`
      : t('app.name'),
    description: data?.bio ?? undefined,
    image: data?.cover_url ?? data?.photo_url ?? null,
    canonicalPath: `/talent/${encodeURIComponent(slug)}`,
  })
  useEffect(() => {
    if (!data) return
    trackListingView({
      listing_type: data.kind === 'JOB_SEEKER' ? 'job_seeker' : 'service',
      listing: data.slug,
      skill: data.skill?.slug,
      location: data.location?.slug,
    })
  }, [data])

  if (talent.isLoading) {
    return (
      <div className="container-page py-10">
        <Skeleton className="h-28 w-full rounded-2xl" />
        <Skeleton className="mt-8 h-40 w-full" />
      </div>
    )
  }

  if (talent.isError || !data) {
    return (
      <div className="container-page py-16">
        <ErrorState error={talent.error} onRetry={() => void talent.refetch()} />
        <div className="mt-6 text-center">
          <Button asChild variant="outline">
            <Link to={directoryPath(data?.kind)}>{t('common.back')}</Link>
          </Button>
        </div>
      </div>
    )
  }

  // A job seeker's page is its own layout (the owners' ticket, 31 Oct 2026):
  // no service request form, no testimonials, no "verified business" badge.
  if (data.kind === 'JOB_SEEKER') return <CandidateProfile data={data} />

  const headline = serviceHeadline(data)
  // The owners' wording: asks about the service by name.
  const whatsapp = whatsappHref(
    data.whatsapp,
    headline
      ? t('talent.whatsappInquiry', { service: headline })
      : t('talent.whatsappMessage', { name: data.display_name }),
  )
  const phone = telHref(data.phone)
  const profilePin = pinOf(data.latitude, data.longitude)
  const skillLabel =
    data.skill?.slug === 'other' && data.custom_skill_text
      ? data.custom_skill_text
      : (data.skill?.name_ar ?? null)

  // Short facts read at a glance; long free text reads as a list. Which is
  // which is decided by the field, not by the profile: a degree is a few
  // words wherever it comes from, a training history is never one line.
  // Only what the person filled in is shown.
  const quickFacts: { key: string; label: string; value: string }[] = []
  if (data.work_mode) {
    quickFacts.push({
      key: 'work_mode',
      label: t('talent.workModeLabel'),
      value: t(WORK_MODE_KEYS[data.work_mode]),
    })
  } else if (data.remote_capable) {
    // A profile from before the question was asked.
    quickFacts.push({
      key: 'remote_capable',
      label: t('talent.remoteCapableLabel'),
      value: t('talent.remoteCapableValue'),
    })
  }
  if (data.years_experience !== null) {
    quickFacts.push({
      key: 'years_experience',
      label: t('talent.field.years_experience'),
      value: t('talent.yearsExperience', { count: data.years_experience }),
    })
  }
  // The degree is a qualification, not a fact about the service: it moved
  // from the tiles into the collapsed qualifications (the owners' services
  // redesign, 31 Oct 2026), as did "looking for", which belongs to a job
  // application rather than a service.
  const shortQualifications = (
    [
      ['highest_degree', 'talent.degreeLabel'],
      ['specialization', 'talent.specializationLabel'],
      ['university', 'talent.universityLabel'],
    ] as const
  ).flatMap(([key, labelKey]) => {
    const value = data[key]
    return value ? [{ key: key as string, label: t(labelKey), value }] : []
  })
  if (data.education_years !== null) {
    shortQualifications.push({
      key: 'education_years',
      label: t('talent.educationYearsLabel'),
      value: t('talent.educationYearsValue', { count: data.education_years }),
    })
  }
  if (data.graduation_date) {
    shortQualifications.push({
      key: 'graduation_date',
      label: t('talent.graduationDateLabel'),
      value: formatDate(data.graduation_date, locale),
    })
  }

  const longQualifications = (
    [
      ['experience', 'talent.experienceLabel'],
      ['professional_training', 'talent.professionalTrainingLabel'],
    ] as const
  ).flatMap(([key, labelKey]) => {
    const value = data[key]?.trim()
    if (!value) return []
    const list = parseList(value)
    // A field that parses to nothing renders nothing: no heading over a
    // lone bullet.
    if (list.items.length === 0 && list.intro.length === 0) return []
    return [{ key: key as string, label: t(labelKey), list }]
  })

  const parsedServices = data.services_offered?.trim() ? parseList(data.services_offered) : null
  const services =
    parsedServices && (parsedServices.items.length > 0 || parsedServices.intro.length > 0)
      ? parsedServices
      : null
  const skills = data.skills_text
    ? isChipList(data.skills_text)
      ? { chips: plainLines(data.skills_text), list: null }
      : { chips: null, list: parseList(data.skills_text) }
    : null

  const hasQualifications =
    shortQualifications.length > 0 ||
    longQualifications.length > 0 ||
    skills !== null ||
    data.languages.length > 0

  // Services and prices lead (the owners' services redesign, 31 Oct 2026);
  // qualifications come last, and collapsed.
  const offers = data.kind === 'SERVICE' ? (data.service_offers ?? []) : []
  const faqs = data.kind === 'SERVICE' ? (data.faqs ?? []) : []
  const sections = [
    services || offers.length > 0 ? { id: 'services', label: t('talent.servicesPricesHeading') } : null,
    data.bio ? { id: 'about', label: t('talent.aboutHeading') } : null,
    data.youtube_video_id ? { id: 'video', label: t('talent.videoHeading') } : null,
    data.images.length > 0 ? { id: 'work', label: t('talent.portfolioHeading') } : null,
    data.kind === 'SERVICE' ? { id: 'reviews', label: t('testimonials.heading') } : null,
    faqs.length > 0 ? { id: 'faq', label: t('serviceFaqs.publicHeading') } : null,
    hasQualifications ? { id: 'qualifications', label: t('talent.qualificationsHeading') } : null,
  ].filter((section): section is { id: string; label: string } => section !== null)

  // The same number as phone and WhatsApp is shown once, with both icons.
  const digits = (value: string | null) => (value ?? '').replace(/\D/g, '')
  const samePhone = Boolean(data.phone && data.whatsapp && digits(data.phone) === digits(data.whatsapp))

  /* Default order, most immediate first. The preferred channel is moved to
     the front of this rather than replacing it. WhatsApp's button is in the
     header, so here it is the number, like the phone. */
  const contactEntries: Record<ContactChannel, ReactNode | null> = {
    WHATSAPP:
      whatsapp && data.whatsapp && !samePhone ? (
        <a
          href={whatsapp}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-3 text-ink-700 hover:text-brand-700"
        >
          <MessageCircle className="h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
          <span className="ltr-nums">{data.whatsapp}</span>
        </a>
      ) : null,
    PHONE: data.phone ? (
      <div className="flex items-center gap-3 text-ink-700">
        <span className="ltr-nums flex-1">{data.phone}</span>
        {samePhone && whatsapp ? (
          <a
            href={whatsapp}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={t('business.whatsappAria')}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-olive-100 text-olive-700 hover:bg-olive-200"
          >
            <MessageCircle className="h-4 w-4" aria-hidden="true" />
          </a>
        ) : null}
        <a
          href={phone ?? '#'}
          aria-label={t('business.callAria')}
          className="flex h-9 w-9 items-center justify-center rounded-full bg-sand-100 text-brand-700 hover:bg-sand-200"
        >
          <Phone className="h-4 w-4" aria-hidden="true" />
        </a>
      </div>
    ) : null,
    EMAIL: data.email ? (
      <a
        href={`mailto:${data.email}`}
        className="flex items-center gap-3 break-all text-ink-700 hover:text-brand-700"
      >
        <Mail className="h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
        {data.email}
      </a>
    ) : null,
    WEBSITE: data.website ? (
      <a
        href={data.website}
        target="_blank"
        rel="noopener noreferrer"
        className="flex items-center gap-3 break-all text-ink-700 hover:text-brand-700"
      >
        <Globe className="h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
        {data.website}
      </a>
    ) : null,
  }

  const preferred: ContactChannel | null =
    samePhone && data.preferred_contact === 'WHATSAPP' ? 'PHONE' : data.preferred_contact
  const contactOrder = preferred
    ? [preferred, ...DEFAULT_CONTACT_ORDER.filter((channel) => channel !== preferred)]
    : DEFAULT_CONTACT_ORDER

  const hasStickyBar = Boolean(whatsapp || phone)

  return (
    <article className={hasStickyBar ? 'pb-28 lg:pb-16' : 'pb-16'}>
      <div className="container-page pt-10">
        <BackLink fallback={directoryPath(data.kind)} />

        {/* No wide cover above the header (the owners' decision, 10 Nov
            2026): the card with the photo is the top of the page. */}
        <div className="mt-4">
          <div className="relative">
            <div className="flex flex-col gap-6 rounded-2xl border border-ink-100 bg-white p-5 shadow-card sm:p-7 lg:flex-row lg:items-start">
              <div className="flex flex-col items-center gap-5 text-center sm:flex-row sm:items-start sm:text-start lg:flex-1">
                <div className="h-32 w-32 shrink-0 overflow-hidden rounded-3xl border-4 border-white bg-sand-100 shadow-card sm:h-36 sm:w-36">
                  {data.photo_url ? (
                    <img
                      src={data.photo_url}
                      alt={t('talent.photoAlt', { name: data.display_name })}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center text-sand-500">
                      <UserRound className="h-14 w-14" aria-hidden="true" />
                    </div>
                  )}
                </div>

                {/* The block follows the page (right to left); only
                    owner-authored text is isolated with its own direction. On
                    the whole block, dir="auto" turned a Latin name into a
                    left-to-right header with its details reversed. */}
                <div className="min-w-0 flex-1 space-y-2">
                  {/* Earned, not given: approved with an identity document
                      on file (the owners' services redesign, 31 Oct 2026). */}
                  {data.id_verified || data.displaced_from ? (
                    <div className="flex flex-wrap justify-center gap-2 sm:justify-start">
                      {data.id_verified ? (
                        <Badge className="bg-olive-100 text-olive-700">
                          <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" />
                          {t('business.verified')}
                        </Badge>
                      ) : null}
                      <DisplacedBadge place={data.displaced_from} />
                    </div>
                  ) : null}
                  <h1 className="text-2xl leading-tight sm:text-3xl">
                    <bdi>{data.display_name}</bdi>
                  </h1>
                  {/* The service headline: what this person does for you. */}
                  {headline ? (
                    <p className="text-lg font-semibold text-brand-700">
                      <bdi>{headline}</bdi>
                    </p>
                  ) : null}
                  <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-sm text-ink-500 sm:justify-start">
                    {data.kind === 'SERVICE' &&
                    data.rating_count > 0 &&
                    data.rating_average !== null ? (
                      <span className="inline-flex items-center gap-1 font-semibold text-ink-700">
                        <Star className="h-4 w-4 fill-amber-400 text-amber-400" aria-hidden="true" />
                        <span className="ltr-nums">
                          {t('testimonials.ratingSummary', {
                            average: Number(data.rating_average).toFixed(1),
                            count: data.rating_count,
                          })}
                        </span>
                      </span>
                    ) : null}
                    {data.location ? (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-4 w-4" aria-hidden="true" />
                        {data.location.name_ar}
                      </span>
                    ) : null}
                    {data.years_experience !== null ? (
                      <span className="ltr-nums">
                        {t('talent.yearsExperience', { count: data.years_experience })}
                      </span>
                    ) : null}
                    <span>
                      {t('talent.memberSince', {
                        date: formatDate(data.approved_at ?? data.created_at, locale),
                      })}
                    </span>
                  </div>
                  {/* The skill links to the filtered list; skipped when it is
                      the headline already. */}
                  {data.skill && skillLabel && skillLabel !== headline ? (
                    <div className="flex flex-wrap justify-center gap-2 sm:justify-start">
                      <Link
                        to={`${directoryPath(data.kind)}?skill=${encodeURIComponent(data.skill.slug)}`}
                        dir="auto"
                        className="rounded-full bg-sand-100 px-3 py-1 text-sm font-medium text-brand-700 hover:bg-sand-200"
                      >
                        {skillLabel}
                      </Link>
                    </div>
                  ) : null}
                </div>
              </div>

              <div className="flex w-full flex-col gap-2 lg:w-80 lg:shrink-0">
                {whatsapp ? (
                  <Button asChild variant="whatsapp" block className="min-h-12 text-base">
                    <a href={whatsapp} target="_blank" rel="noopener noreferrer">
                      <MessageCircle className="h-5 w-5" aria-hidden="true" />
                      {t('business.whatsappCta')}
                    </a>
                  </Button>
                ) : null}
                <div className="grid grid-cols-2 gap-2">
                  {phone ? (
                    <Button asChild variant="outline" block className="px-3">
                      <a href={phone}>
                        <Phone className="h-4 w-4" aria-hidden="true" />
                        {t('business.callCta')}
                      </a>
                    </Button>
                  ) : null}
                  <Button
                    asChild
                    variant="outline"
                    block
                    className={phone ? 'whitespace-nowrap px-3' : 'col-span-2 px-3'}
                  >
                    <a href="#request">{t('serviceRequests.askHeading')}</a>
                  </Button>
                </div>
                {/* Only when the person chose to offer it (23 Dec 2026). */}
                {data.has_cv ? (
                  <Button asChild variant="outline" block>
                    <a href={publicTalentApi.cvUrl(data.slug)} download>
                      <Download className="h-4 w-4" aria-hidden="true" />
                      {t('candidate.downloadCv')}
                    </a>
                  </Button>
                ) : null}
                <div className="flex justify-center gap-2 lg:justify-end">
                  <ShareButton title={data.display_name} text={data.bio ?? undefined} />
                  <FavouriteButton
                    subject="TALENT"
                    slug={data.slug}
                    title={data.display_name}
                    imageUrl={data.photo_url}
                  />
                </div>
              </div>
            </div>
          </div>
        </div>

        {quickFacts.length > 0 || data.languages.length > 0 ? (
          <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {quickFacts.map(({ key, label, value }) => (
              <div key={key} className="rounded-xl border border-ink-100 bg-white p-4">
                <dt className="text-xs font-semibold text-ink-500">{label}</dt>
                <dd className="mt-1 font-semibold text-ink-800" dir="auto">
                  {value}
                </dd>
              </div>
            ))}
            {data.languages.length > 0 ? (
              <div className="rounded-xl border border-ink-100 bg-white p-4">
                <dt className="text-xs font-semibold text-ink-500">{t('talent.languagesLabel')}</dt>
                <dd className="mt-1 font-semibold text-ink-800">
                  {data.languages.map((language) => language.name).join(' · ')}
                </dd>
              </div>
            ) : null}
          </dl>
        ) : null}

        {sections.length > 1 ? (
          <nav
            aria-label={t('talent.sectionsLabel')}
            className="sticky top-[7.25rem] z-20 mt-6 flex gap-2 overflow-x-auto rounded-xl border border-ink-100 bg-white/95 p-2 shadow-card backdrop-blur"
          >
            {sections.map((section) => (
              <a
                key={section.id}
                href={`#${section.id}`}
                className="shrink-0 whitespace-nowrap rounded-lg px-4 py-2 text-sm font-semibold text-ink-700 hover:bg-sand-100 hover:text-brand-800"
              >
                {section.label}
              </a>
            ))}
          </nav>
        ) : null}

        <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_20rem]">
          <div className="min-w-0 space-y-8">
            {services || offers.length > 0 ? (
              <section
                id="services"
                aria-labelledby="services-heading"
                className="scroll-mt-48 rounded-2xl border border-ink-100 bg-white p-5 sm:p-6"
              >
                <h2 id="services-heading" className="mb-1 text-xl">
                  {t('talent.servicesPricesHeading')}
                </h2>
                {/* The priced services first; the free text after, for
                    anything that is not a priced line. */}
                {offers.length > 0 ? (
                  <ul className="mt-3 grid gap-3 sm:grid-cols-2">
                    {offers.map((offer) => {
                      const price = formatOfferPrice(offer, t)
                      return (
                        <li
                          key={offer.id}
                          className="flex flex-col overflow-hidden rounded-xl border border-ink-100 bg-sand-50"
                        >
                          {/* A photo of the service, like a product card
                              (the owners' review, 12 Nov 2026). */}
                          {offer.image_url ? (
                            <img
                              src={offer.image_url}
                              alt=""
                              loading="lazy"
                              className="aspect-[4/3] w-full object-cover"
                            />
                          ) : null}
                          <div className="flex flex-1 flex-col p-4">
                          <div className="flex items-start justify-between gap-3">
                            <p className="font-semibold text-ink-800" dir="auto">
                              {offer.title}
                            </p>
                            <p
                              className={
                                price
                                  ? 'ltr-nums shrink-0 font-bold text-brand-800'
                                  : 'shrink-0 text-sm text-ink-500'
                              }
                            >
                              {price ?? t('serviceOffers.onRequest')}
                            </p>
                          </div>
                          {offer.description ? (
                            <p className="mt-1 text-sm text-ink-500" dir="auto">
                              {offer.description}
                            </p>
                          ) : null}
                          <div className="mt-auto flex justify-end pt-3">
                            <Button asChild size="sm" variant="outline">
                              <a href="#request" onClick={() => setRequested(offer.title)}>
                                {t('talent.requestThisService')}
                              </a>
                            </Button>
                          </div>
                          </div>
                        </li>
                      )
                    })}
                  </ul>
                ) : null}
                {services ? (
                  <>
                  {services.intro.map((line) => (
                    <p key={line} className="text-sm text-ink-500" dir="auto">
                      {line}
                    </p>
                  ))}
                  <ul className="mt-3 grid gap-3 sm:grid-cols-2">
                    {services.items.map((item, index) => (
                      <li
                        key={index}
                        className="flex flex-col rounded-xl border border-ink-100 bg-sand-50 p-4"
                      >
                        <p className="font-semibold text-ink-800" dir="auto">
                          {item.main}
                        </p>
                        {item.sub.map((line) => (
                          <p key={line} className="mt-1 text-sm text-ink-500" dir="auto">
                            {line}
                          </p>
                        ))}
                        {/* Jumps to the request form with this service already
                            written into it. */}
                        <div className="mt-auto flex justify-end pt-3">
                          <Button asChild size="sm" variant="outline">
                            <a href="#request" onClick={() => setRequested(item.main)}>
                              {t('talent.requestThisService')}
                            </a>
                          </Button>
                        </div>
                      </li>
                    ))}
                  </ul>
                  </>
                ) : null}
              </section>
            ) : null}

            {data.bio ? (
              <section
                id="about"
                aria-labelledby="bio-heading"
                className="scroll-mt-48 rounded-2xl border border-ink-100 bg-white p-5 sm:p-6"
              >
                <h2 id="bio-heading" className="mb-3 text-xl">
                  {t('talent.aboutHeading')}
                </h2>
                <p className="whitespace-pre-line leading-relaxed text-ink-700" dir="auto">
                  {data.bio}
                </p>
              </section>
            ) : null}

            {/* After the written bio: a person introducing themselves in their
                own voice belongs where the reader is still deciding whether to
                keep reading. Their own photo is the poster, so no third-party
                request is made until someone taps. */}
            {data.youtube_video_id ? (
              <section id="video" aria-labelledby="video-heading" className="scroll-mt-48">
                <h2 id="video-heading" className="mb-3 text-xl">
                  {t('talent.videoHeading')}
                </h2>
                <YouTubePlayer
                  videoId={data.youtube_video_id}
                  poster={data.photo_url}
                  title={data.display_name}
                  playLabel={t('video.playAria')}
                />
              </section>
            ) : null}

            {(data.work_videos ?? []).length > 0 ? (
              <section
                id="work-videos"
                aria-labelledby="work-videos-heading"
                className="scroll-mt-48"
              >
                <h2 id="work-videos-heading" className="mb-3 text-xl">
                  {t('workVideos.heading')}
                </h2>
                <WorkVideos videos={data.work_videos ?? []} />
              </section>
            ) : null}

            {data.images.length > 0 ? (
              <section id="work" aria-labelledby="portfolio-heading" className="scroll-mt-48">
                <h2 id="portfolio-heading" className="mb-3 text-xl">
                  {t('talent.portfolioHeading')}
                </h2>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {data.images.map((image, index) => (
                    <button
                      key={image.id}
                      type="button"
                      onClick={() => setGalleryIndex(index)}
                      className="group overflow-hidden rounded-xl border border-ink-100 bg-sand-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                    >
                      <img
                        src={image.url}
                        alt={
                          image.caption ??
                          t('talent.portfolioImageAlt', { name: data.display_name })
                        }
                        loading="lazy"
                        className="h-32 w-full object-cover transition-transform duration-300 group-hover:scale-105 sm:h-44"
                      />
                    </button>
                  ))}
                </div>
                <GalleryLightbox
                  title={t('talent.portfolioHeading')}
                  images={data.images}
                  index={galleryIndex}
                  onIndexChange={setGalleryIndex}
                />
              </section>
            ) : null}

            {/* A service only, and always rendered there, as on a business
                page: the form is the point, and the first person who wants
                to leave one must have somewhere to do it. A job application
                takes no testimonials. */}
            {data.kind === 'SERVICE' ? (
              <div id="reviews" className="scroll-mt-48 space-y-8">
                <TestimonialList
                  testimonials={data.testimonials}
                  average={data.rating_average}
                  count={data.rating_count}
                  breakdown
                />
                <TestimonialForm slug={data.slug} target="talent" />
              </div>
            ) : null}

            {/* The provider's own answers, one opened at a time. */}
            {faqs.length > 0 ? (
              <section
                id="faq"
                aria-labelledby="faq-heading"
                className="scroll-mt-48 rounded-2xl border border-ink-100 bg-white p-5 sm:p-6"
              >
                <h2 id="faq-heading" className="mb-3 text-xl">
                  {t('serviceFaqs.publicHeading')}
                </h2>
                <div className="divide-y divide-ink-100">
                  {faqs.map((faq) => (
                    <details key={faq.id} className="group py-3">
                      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 font-semibold text-ink-800">
                        <span dir="auto">{faq.question}</span>
                        <ChevronDown
                          className="h-4 w-4 shrink-0 text-ink-400 transition-transform group-open:rotate-180"
                          aria-hidden="true"
                        />
                      </summary>
                      <p className="mt-2 whitespace-pre-line text-ink-600" dir="auto">
                        {faq.answer}
                      </p>
                    </details>
                  ))}
                </div>
              </section>
            ) : null}
            {hasQualifications ? (
              <details
                id="qualifications"
                className="group scroll-mt-48 rounded-2xl border border-ink-100 bg-white p-5 sm:p-6"
              >
                <summary className="cursor-pointer list-none text-xl font-bold marker:hidden">
                  <h2 className="inline text-xl">{t('talent.qualificationsHeading')}</h2>
                </summary>
                <div className="mt-5 space-y-5">
                {shortQualifications.length > 0 ? (
                  <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    {shortQualifications.map(({ key, label, value }) => (
                      <div key={key} className="rounded-xl border border-ink-100 p-3">
                        <dt className="text-xs font-semibold text-ink-500">{label}</dt>
                        <dd className="mt-1 font-semibold text-ink-800" dir="auto">
                          {value}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : null}

                {longQualifications.map(({ key, label, list }) => (
                  <div key={key}>
                    <h3 className="mb-2 text-base font-bold text-brand-800">{label}</h3>
                    <ProfileList list={list} />
                  </div>
                ))}

                {skills ? (
                  <div>
                    <h3 className="mb-2 text-base font-bold text-brand-800">
                      {t('talent.skillsLabel')}
                    </h3>
                    {skills.chips ? (
                      <ul dir={textDirection(skills.chips.join(' '))} className="flex flex-wrap gap-2">
                        {skills.chips.map((chip) => (
                          <li
                            key={chip}
                            dir="auto"
                            className="rounded-full bg-olive-100 px-3 py-1.5 text-sm text-olive-800"
                          >
                            {chip}
                          </li>
                        ))}
                      </ul>
                    ) : skills.list ? (
                      <ProfileList list={skills.list} />
                    ) : null}
                  </div>
                ) : null}

                {data.languages.length > 0 ? (
                  <div>
                    <h3 className="mb-2 text-base font-bold text-brand-800">
                      {t('talent.languagesLabel')}
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {data.languages.map((language) => (
                        <Badge key={language.id} className="bg-sand-100 text-ink-700">
                          {language.name}
                          <span className="text-ink-500">
                            {t(PROFICIENCY_KEYS[language.proficiency])}
                          </span>
                        </Badge>
                      ))}
                    </div>
                  </div>
                ) : null}
                </div>
              </details>
            ) : null}

          </div>

          <aside className="space-y-4">
            <Card>
              <CardBody className="space-y-4">
                <h2 className="text-lg font-bold">{t('business.contactHeading')}</h2>

                {/* Ordered, not filtered: everything the person filled in is
                    here, and `preferred_contact` only decides which comes
                    first. A profile offering four ways to be reached is
                    really offering none — a visitor takes the first one,
                    which may be the one nobody answers. */}
                {contactOrder.map((channel) => {
                  const entry = contactEntries[channel]
                  if (!entry) return null
                  return (
                    <div key={channel} className="space-y-1">
                      {channel === preferred ? (
                        <p className="text-xs font-semibold uppercase tracking-wide text-brand-600">
                          {t('talent.preferredBadge')}
                        </p>
                      ) : null}
                      {entry}
                    </div>
                  )
                })}

                {/* The pin, and a way to get there from it. */}
                <ListingMap pin={profilePin} />
                {profilePin ? (
                  <Button asChild variant="outline" block>
                    <a href={googleMapsHref(profilePin)} target="_blank" rel="noopener noreferrer">
                      <MapPin className="h-4 w-4" aria-hidden="true" />
                      {t('business.locationCta')}
                    </a>
                  </Button>
                ) : null}
              </CardBody>
            </Card>

            <FollowLinks links={data.social_links ?? []} />

            {/* Beside the WhatsApp button, not instead of it: the message
                gets a faster answer, the stored request is what survives the
                answer not coming. The header's "request" button jumps here. */}
            <div id="request" className="scroll-mt-48">
              <ServiceRequestForm
                slug={slug}
                whatsappLink={whatsapp}
                callLink={phone}
                prefill={requested}
              />
            </div>

            <Button asChild variant="outline" block>
              <Link to={directoryPath(data?.kind)}>{t('common.back')}</Link>
            </Button>
          </aside>
        </div>
      </div>

      {/* On a phone the header scrolls away; the two ways to reach the person
          stay under the thumb. Short labels, so the header's full ones stay
          the page's only "chat on WhatsApp" and "call now" links. */}
      {hasStickyBar ? (
        <div className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-3 gap-2 border-t border-ink-100 bg-white/95 px-4 pb-4 pt-3 shadow-lift backdrop-blur lg:hidden">
          {whatsapp ? (
            <Button asChild variant="whatsapp" block className={phone ? 'col-span-2' : 'col-span-3'}>
              <a href={whatsapp} target="_blank" rel="noopener noreferrer">
                <MessageCircle className="h-4 w-4" aria-hidden="true" />
                {t('talent.stickyWhatsapp')}
              </a>
            </Button>
          ) : null}
          {phone ? (
            <Button asChild variant="outline" block className={whatsapp ? '' : 'col-span-3'}>
              <a href={phone}>
                <Phone className="h-4 w-4" aria-hidden="true" />
                {t('talent.stickyCall')}
              </a>
            </Button>
          ) : null}
        </div>
      ) : null}
    </article>
  )
}

/** A long free-text field as a list: one item per entry, each in its own
 *  direction, so an English list reads left-aligned on an Arabic page. */
function ProfileList({ list }: { list: ParsedList }) {
  // One direction for the whole list, so the bullets stay on one side.
  const dir = textDirection(list.items.map((item) => item.main).join(' '))
  return (
    <>
      {list.intro.map((line) => (
        <p key={line} className="mb-1 text-sm text-ink-500" dir="auto">
          {line}
        </p>
      ))}
      <ul
        dir={dir}
        className="list-disc space-y-1.5 ps-5 text-start leading-relaxed text-ink-700 marker:text-brand-500"
      >
        {list.items.map((item, index) => (
          <li key={index}>
            {item.main}
            {item.sub.map((line) => (
              <span key={line} className="block text-sm text-ink-500" dir="auto">
                {line}
              </span>
            ))}
          </li>
        ))}
      </ul>
    </>
  )
}
