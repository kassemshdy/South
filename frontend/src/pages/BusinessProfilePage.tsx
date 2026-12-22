import { useQuery } from '@tanstack/react-query'
import {
  BadgeCheck,
  Facebook,
  Globe,
  Instagram,
  Link2,
  MapPin,
  MessageCircle,
  Music2,
  Phone,
  Search,
  ShoppingBag,
  Store,
  Youtube,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { Badge } from '@/components/ui/Badge'
import { BackLink } from '@/components/ui/BackLink'
import { Button } from '@/components/ui/Button'
import { DisplacedBadge } from '@/components/ui/DisplacedBadge'
import { Card, CardBody } from '@/components/ui/Card'
import { YouTubePlayer } from '@/components/ui/YouTubePlayer'
import { GalleryLightbox } from '@/components/ui/GalleryLightbox'
import { ShareButton } from '@/components/ui/ShareButton'
import { AddToCartButton } from '@/features/cart/AddToCartButton'
import { FavouriteButton } from '@/features/favourites/FavouriteButton'
import { ProductQuickView } from '@/features/items/ProductQuickView'
import { ListingMap } from '@/features/map/ListingMap'
import { pinOf } from '@/features/map/types'
import { TestimonialForm } from '@/features/testimonials/TestimonialForm'
import { TestimonialList } from '@/features/testimonials/TestimonialList'
import { Skeleton } from '@/components/ui/Skeleton'
import { ErrorState } from '@/components/ui/States'
import { publicBusinessApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import { useSeo } from '@/hooks/useSeo'
import { trackListingView } from '@/services/analytics'
import { DeliveryInfo } from '@/features/delivery/DeliveryInfo'
import { useI18n, useT } from '@/i18n'
import type { SocialPlatform } from '@/types/api'
import { formatDate, formatPrice, PLATFORM_KEYS, telHref, whatsappHref } from '@/utils/format'
import { matchesSearch } from '@/utils/search'
import { CardImage } from '@/components/ui/CardImage'

const PLATFORM_ICONS: Record<SocialPlatform, typeof Instagram> = {
  INSTAGRAM: Instagram,
  FACEBOOK: Facebook,
  TIKTOK: Music2,
  YOUTUBE: Youtube,
  WHATSAPP: MessageCircle,
  WEBSITE: Globe,
}

export function BusinessProfilePage() {
  const { slug = '' } = useParams()
  const t = useT()
  const { locale } = useI18n()
  // The gallery photo open in the lightbox, if any.
  const [galleryIndex, setGalleryIndex] = useState<number | null>(null)
  const [itemQuery, setItemQuery] = useState('')
  // Which product's quick view is open, if any.
  const [openItemId, setOpenItemId] = useState<string | null>(null)

  const business = useQuery({
    queryKey: queryKeys.business(slug),
    queryFn: () => publicBusinessApi.bySlug(slug),
    enabled: slug.length > 0,
  })

  const data = business.data
  // An address the shop had before it was renamed: move to its current one,
  // in place, so the old link keeps working (the owners' request, 6 Nov 2026).
  const navigate = useNavigate()
  useEffect(() => {
    if (data && data.slug !== slug) {
      navigate(`/business/${encodeURIComponent(data.slug)}${window.location.search}`, {
        replace: true,
      })
    }
  }, [data, slug, navigate])
  useSeo({
    title: data
      ? data.location
        ? `${data.name} — ${data.location.name_ar} | ${t('app.name')}`
        : `${data.name} | ${t('app.name')}`
      : t('app.name'),
    description: data?.short_description ?? undefined,
    image: data?.cover_url ?? data?.logo_url ?? null,
    canonicalPath: `/business/${encodeURIComponent(data?.slug ?? slug)}`,
  })
  useEffect(() => {
    if (!data) return
    trackListingView({
      listing_type: 'business',
      listing: data.slug,
      category: data.category?.slug,
      location: data.location?.slug,
    })
  }, [data])

  if (business.isLoading) {
    return (
      <div className="container-page py-10">
        <Skeleton className="h-52 w-full rounded-2xl sm:h-64" />
        <Skeleton className="mt-6 h-8 w-1/2" />
        <Skeleton className="mt-3 h-4 w-1/3" />
        <Skeleton className="mt-8 h-40 w-full" />
      </div>
    )
  }

  if (business.isError || !data) {
    return (
      <div className="container-page py-16">
        <ErrorState error={business.error} onRetry={() => void business.refetch()} />
        <div className="mt-6 text-center">
          <Button asChild variant="outline">
            <Link to="/products">{t('nav.products')}</Link>
          </Button>
        </div>
      </div>
    )
  }

  const whatsapp = whatsappHref(
    data.whatsapp,
    t('business.whatsappMessage', { name: data.name }),
  )
  const phone = telHref(data.phone)
  const visibleItems = data.items.filter((item) =>
    matchesSearch(itemQuery, item.title, item.description),
  )
  const mapsUrl =
    data.maps_url ??
    (data.latitude !== null && data.longitude !== null
      ? `https://www.google.com/maps/search/?api=1&query=${data.latitude},${data.longitude}`
      : null)

  return (
    <article className="pb-16">
      <div className="container-page py-3">
        <BackLink fallback="/products" />
      </div>
      <div className="relative h-52 bg-sand-200 sm:h-72">
        {data.cover_url ? (
          <img
            src={data.cover_url}
            alt={t('business.coverAlt', { name: data.name })}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full items-center justify-center text-sand-500">
            <Store className="h-16 w-16" aria-hidden="true" />
          </div>
        )}
      </div>

      <div className="container-page">
        {/* The cover image above is `relative` for its own layout, which makes
            it a positioned element — without z-index here too, it would paint
            over this non-positioned card (and the logo inside it) wherever
            the negative margin makes them overlap, regardless of DOM order. */}
        <div className="relative z-10 -mt-14 flex flex-col gap-4 rounded-2xl border border-ink-100 bg-white p-6 shadow-card sm:flex-row sm:items-end">
          <div className="h-24 w-24 shrink-0 overflow-hidden rounded-2xl border-4 border-white bg-sand-100 shadow-card">
            {data.logo_url ? (
              <img
                src={data.logo_url}
                alt={t('business.logoAlt', { name: data.name })}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full items-center justify-center text-sand-500">
                <Store className="h-9 w-9" aria-hidden="true" />
              </div>
            )}
          </div>

          {/* The block follows the page (right to left); only owner-authored
              text is isolated with its own direction. On the whole block,
              dir="auto" turned a Latin name into a left-to-right header with
              its badges and details reversed. */}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl sm:text-3xl">
                <bdi>{data.name}</bdi>
              </h1>
              <Badge className="bg-olive-100 text-olive-700">
                <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" />
                {t('business.verified')}
              </Badge>
              <DisplacedBadge place={data.displaced_from} />
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-500">
              {data.category ? (
                <Link to={`/products?category=${encodeURIComponent(data.category.slug)}`} dir="auto" className="font-semibold text-brand-700 hover:underline">
                  {data.custom_category_text || data.category.name_ar}
                </Link>
              ) : null}
              {data.location ? (
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-4 w-4" aria-hidden="true" />
                  {data.location.name_ar}
                </span>
              ) : null}
            </div>
          </div>

          <div className="flex shrink-0 gap-2">
            <ShareButton title={data.name} text={data.short_description ?? undefined} />
            <FavouriteButton
              subject="BUSINESS"
              slug={data.slug}
              title={data.name}
              imageUrl={data.cover_url ?? data.logo_url}
            />
          </div>
        </div>

        {/* Contact CTAs sit directly under the header: on a phone this is the
            single most important action on the page. */}
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {data.online_store_url ? (
            <Button asChild variant="secondary" size="lg" block className="sm:col-span-2">
              <a href={data.online_store_url} target="_blank" rel="noopener noreferrer">
                <ShoppingBag className="h-5 w-5" aria-hidden="true" />
                {t('business.visitStore')}
              </a>
            </Button>
          ) : null}
          {whatsapp ? (
            <Button asChild variant="whatsapp" size="lg" block>
              <a
                href={whatsapp}
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => publicBusinessApi.countContactClick(data.slug)}
              >
                <MessageCircle className="h-5 w-5" aria-hidden="true" />
                {t('business.whatsappCta')}
              </a>
            </Button>
          ) : null}
          {phone ? (
            <Button asChild size="lg" block>
              <a href={phone} onClick={() => publicBusinessApi.countContactClick(data.slug)}>
                <Phone className="h-5 w-5" aria-hidden="true" />
                {t('business.callCta')}
              </a>
            </Button>
          ) : null}
        </div>

        <DeliveryInfo terms={data} className="mt-4" />

        <div className="mt-8 grid gap-8 lg:grid-cols-3">
          <div className="space-y-8 lg:col-span-2">
            {data.description || data.short_description ? (
              <section aria-labelledby="about-heading">
                <h2 id="about-heading" className="mb-3 text-xl">
                  {t('business.aboutHeading')}
                </h2>
                <Card>
                  <CardBody>
                    <p className="whitespace-pre-line leading-loose text-ink-700" dir="auto">
                      {data.description || data.short_description}
                    </p>
                  </CardBody>
                </Card>
              </section>
            ) : null}

            {/* Directly after the written description, because it is the same
                thing said out loud — and before the product list, which is
                what someone does next if the introduction convinced them.
                The cover photo is the poster, so the frame shows the listing
                rather than a black rectangle and the page still makes no
                third-party request until a visitor taps. */}
            {data.youtube_video_id ? (
              <section aria-labelledby="video-heading">
                <h2 id="video-heading" className="mb-3 text-xl">
                  {t('business.videoHeading')}
                </h2>
                <YouTubePlayer
                  videoId={data.youtube_video_id}
                  poster={data.cover_url ?? data.logo_url}
                  title={data.name}
                  playLabel={t('video.playAria')}
                />
              </section>
            ) : null}

            {data.institution_name || data.founding_date || data.production_nature ? (
              <section aria-labelledby="producer-heading">
                <h2 id="producer-heading" className="mb-3 text-xl">
                  {t('business.producerHeading')}
                </h2>
                <Card>
                  <CardBody>
                    <dl className="grid gap-4 sm:grid-cols-2">
                      {data.institution_name ? (
                        <div>
                          <dt className="text-sm font-semibold text-ink-500">
                            {t('business.institutionLabel')}
                          </dt>
                          <dd className="mt-1 text-ink-700">{data.institution_name}</dd>
                        </div>
                      ) : null}
                      {data.founding_date ? (
                        <div>
                          <dt className="text-sm font-semibold text-ink-500">
                            {t('business.foundingDateLabel')}
                          </dt>
                          <dd className="mt-1 text-ink-700">
                            {formatDate(data.founding_date, locale)}
                          </dd>
                        </div>
                      ) : null}
                      {data.production_nature ? (
                        <div className="sm:col-span-2">
                          <dt className="text-sm font-semibold text-ink-500">
                            {t('business.productionLabel')}
                          </dt>
                          <dd className="mt-1 whitespace-pre-line leading-relaxed text-ink-700" dir="auto">
                            {data.production_nature}
                          </dd>
                        </div>
                      ) : null}
                    </dl>
                  </CardBody>
                </Card>
              </section>
            ) : null}

            {data.items.length > 0 ? (
              <section aria-labelledby="items-heading">
                <h2 id="items-heading" className="mb-3 text-xl">
                  {t('business.itemsHeading')}
                </h2>
                {/* Searching inside the shop, at the owners' request (round
                    3): the products page lists shops, so this is where a
                    visitor looks for one product. Every item is already on
                    the page, so it filters here rather than asking again. */}
                <div className="relative mb-4">
                  <label htmlFor="items-search" className="sr-only">
                    {t('business.itemsSearchLabel')}
                  </label>
                  <Search
                    className="pointer-events-none absolute inset-y-0 start-4 my-auto h-5 w-5 text-ink-300"
                    aria-hidden="true"
                  />
                  <input
                    id="items-search"
                    type="search"
                    value={itemQuery}
                    onChange={(event) => setItemQuery(event.target.value)}
                    placeholder={t('business.itemsSearchLabel')}
                    className="h-12 w-full rounded-xl border-2 border-ink-100 bg-white ps-12 pe-4 text-[15px] placeholder:text-ink-300 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                  />
                </div>
                {visibleItems.length === 0 ? (
                  <p className="rounded-xl bg-sand-50 p-4 text-sm text-ink-500">
                    {t('business.itemsNoMatch')}
                  </p>
                ) : null}
                <div className="grid gap-4 sm:grid-cols-2">
                  {visibleItems.map((item) => {
                    const cart = item.is_available ? (
                      <AddToCartButton
                        block
                        target={{
                          businessSlug: data.slug,
                          businessName: data.name,
                          whatsapp: data.whatsapp,
                          phone: data.phone,
                        }}
                        line={{
                          itemId: item.id,
                          title: item.title,
                          price: item.price,
                          currency: item.currency,
                          imageUrl: item.image_url,
                          quantity: 1,
                        }}
                      />
                    ) : null
                    return (
                      <Card key={item.id} className={item.is_available ? '' : 'opacity-60'}>
                        {/* The photo and the name open the quick view. As on the
                            directory's cards, the photo is a mouse target only
                            and the heading's button is the one control a
                            keyboard or screen reader meets; the cart button
                            stays its own control rather than sitting inside it. */}
                        {item.image_url ? (
                          <button
                            type="button"
                            tabIndex={-1}
                            aria-hidden="true"
                            onClick={() => setOpenItemId(item.id)}
                            className="block w-full"
                          >
                            <CardImage src={item.image_url} thumbSrc={item.image_thumb_url} alt="" loading="lazy" className="h-40 w-full rounded-t-2xl object-cover" />
                          </button>
                        ) : null}
                        <div className="flex items-start justify-between gap-3 px-4 pt-4">
                          <h3 className="font-bold text-ink-900">
                            <button
                              type="button"
                              onClick={() => setOpenItemId(item.id)}
                              className="text-start hover:text-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600"
                            >
                              {item.title}
                            </button>
                          </h3>
                          {formatPrice(item.price, item.currency) ? (
                            <span className="ltr-nums shrink-0 rounded-lg bg-sand-100 px-2.5 py-1 text-sm font-bold text-brand-800">
                              {formatPrice(item.price, item.currency)}
                            </span>
                          ) : null}
                        </div>
                        <CardBody className="p-4 pt-0">
                          {item.description ? (
                            <p className="mt-1.5 line-clamp-3 text-sm leading-relaxed text-ink-500">{item.description}</p>
                          ) : null}
                          {cart ? (
                            <div className="mt-3">{cart}</div>
                          ) : (
                            <Badge className="mt-3 bg-ink-100 text-ink-700">
                              {t('business.itemUnavailable')}
                            </Badge>
                          )}
                        </CardBody>
                        <ProductQuickView
                          item={item}
                          open={openItemId === item.id}
                          onOpenChange={(open) => setOpenItemId(open ? item.id : null)}
                          action={cart}
                          businessName={data.name}
                        />
                      </Card>
                    )
                  })}
                </div>
              </section>
            ) : null}

            {data.images.length > 0 ? (
              <section aria-labelledby="gallery-heading">
                <h2 id="gallery-heading" className="mb-3 text-xl">
                  {t('business.galleryHeading')}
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
                        alt={image.caption ?? t('business.galleryImageAlt', { name: data.name })}
                        loading="lazy"
                        className="h-32 w-full object-cover transition-transform duration-300 group-hover:scale-105 sm:h-40"
                      />
                    </button>
                  ))}
                </div>
                <GalleryLightbox
                  title={t('business.galleryHeading')}
                  images={data.images}
                  index={galleryIndex}
                  onIndexChange={setGalleryIndex}
                />
              </section>
            ) : null}

            {/* Always rendered, unlike the gallery and item sections above:
                the form is the point, and hiding the whole block when a
                listing has no testimonials yet would mean the first person
                who wanted to leave one had nowhere to do it. */}
            <TestimonialList
              testimonials={data.testimonials}
              average={data.rating_average}
              count={data.rating_count}
            />
            <TestimonialForm slug={data.slug} />
          </div>

          <aside className="space-y-4">
            <Card>
              <CardBody className="space-y-4">
                <h2 className="text-lg font-bold">{t('business.contactHeading')}</h2>

                {data.phone ? (
                  <a href={telHref(data.phone) ?? '#'} className="flex items-center gap-3 text-ink-700 hover:text-brand-700">
                    <Phone className="h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
                    <span className="ltr-nums">{data.phone}</span>
                  </a>
                ) : null}

                {data.whatsapp && whatsapp ? (
                  <a href={whatsapp} target="_blank" rel="noopener noreferrer" className="flex items-center gap-3 text-ink-700 hover:text-brand-700">
                    <MessageCircle className="h-5 w-5 shrink-0 text-[#25D366]" aria-hidden="true" />
                    <span className="ltr-nums">{data.whatsapp}</span>
                  </a>
                ) : null}

                {data.website ? (
                  <a href={data.website} target="_blank" rel="noopener noreferrer" className="flex items-center gap-3 break-all text-ink-700 hover:text-brand-700">
                    <Globe className="h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
                    <span className="ltr-nums">{data.website}</span>
                  </a>
                ) : null}

                {data.address_text ? (
                  <p className="flex items-start gap-3 text-ink-700">
                    <MapPin className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
                    {data.address_text}
                  </p>
                ) : null}

                <ListingMap pin={pinOf(data.latitude, data.longitude)} />

                {mapsUrl ? (
                  <Button asChild variant="outline" block>
                    <a href={mapsUrl} target="_blank" rel="noopener noreferrer">
                      <MapPin className="h-4 w-4" aria-hidden="true" />
                      {t('business.locationCta')}
                    </a>
                  </Button>
                ) : null}
              </CardBody>
            </Card>

            {data.social_links.length > 0 ? (
              <Card>
                <CardBody className="space-y-3">
                  <h2 className="text-lg font-bold">{t('business.followHeading')}</h2>
                  {data.social_links.map((link) => {
                    const Icon = PLATFORM_ICONS[link.platform] ?? Link2
                    return (
                      <a
                        key={link.platform}
                        href={link.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-3 rounded-lg p-2 text-ink-700 transition-colors hover:bg-sand-100 hover:text-brand-700"
                      >
                        <Icon className="h-5 w-5 shrink-0 text-brand-600" aria-hidden="true" />
                        {t(PLATFORM_KEYS[link.platform])}
                      </a>
                    )
                  })}
                </CardBody>
              </Card>
            ) : null}
          </aside>
        </div>
      </div>
    </article>
  )
}
