import { useQuery } from '@tanstack/react-query'
import { MessageCircle, Package, Phone, ShoppingBag, Store } from 'lucide-react'
import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'

import { Badge } from '@/components/ui/Badge'
import { BackLink } from '@/components/ui/BackLink'
import { Button } from '@/components/ui/Button'
import { DisplacedBadge } from '@/components/ui/DisplacedBadge'
import { Card, CardBody } from '@/components/ui/Card'
import { ShareButton } from '@/components/ui/ShareButton'
import { SocialShare } from '@/components/ui/SocialShare'
import { AddToCartButton } from '@/features/cart/AddToCartButton'
import { FavouriteButton } from '@/features/favourites/FavouriteButton'
import { hasProductFacts, ProductFacts } from '@/features/items/ProductFacts'
import { ProductGallery } from '@/features/items/ProductGallery'
import { RelatedProducts, TrendingProducts } from '@/features/items/RelatedProducts'
import { RelatedWorkshops } from '@/features/workshops/RelatedWorkshops'
import { Skeleton } from '@/components/ui/Skeleton'
import { ErrorState } from '@/components/ui/States'
import { useSeo } from '@/hooks/useSeo'
import { trackListingView } from '@/services/analytics'
import { DeliveryInfo } from '@/features/delivery/DeliveryInfo'
import { useT } from '@/i18n'
import { publicBusinessApi, publicItemApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import { formatPrice, telHref, whatsappHref } from '@/utils/format'

export function ProductProfilePage() {
  const { slug = '' } = useParams()
  const t = useT()

  const product = useQuery({
    queryKey: queryKeys.product(slug),
    queryFn: () => publicItemApi.bySlug(slug),
    enabled: slug.length > 0,
  })

  const data = product.data
  useSeo({
    title: data ? `${data.title} — ${data.business.name} | ${t('app.name')}` : t('app.name'),
    description: data?.description ?? undefined,
    image: data?.image_url ?? null,
    canonicalPath: `/product/${encodeURIComponent(slug)}`,
  })
  useEffect(() => {
    if (!data) return
    trackListingView({
      listing_type: 'product',
      listing: data.slug,
      category: (data.category ?? data.business.category)?.slug,
      location: data.business.location?.slug,
      shop: data.business.slug,
    })
  }, [data])

  if (product.isLoading) {
    return (
      <div className="container-page py-10">
        <Skeleton className="h-64 w-full rounded-2xl" />
        <Skeleton className="mt-6 h-8 w-1/2" />
        <Skeleton className="mt-3 h-4 w-1/3" />
      </div>
    )
  }

  if (product.isError || !data) {
    return (
      <div className="container-page py-16">
        <ErrorState error={product.error} onRetry={() => void product.refetch()} />
        <div className="mt-6 text-center">
          <Button asChild variant="outline">
            <Link to="/products">{t('products.backToDirectory')}</Link>
          </Button>
        </div>
      </div>
    )
  }

  const businessUrl = `/business/${encodeURIComponent(data.business.slug)}`
  const whatsapp = whatsappHref(
    data.business.whatsapp,
    t('business.whatsappMessage', { name: data.business.name }),
  )
  const phone = telHref(data.business.phone)
  const price = formatPrice(data.price, data.currency)
  const shareText = price
    ? t('products.shareText', { name: data.title, price, business: data.business.name })
    : t('products.shareTextNoPrice', { name: data.title, business: data.business.name })

  return (
    <article className="container-page py-10">
      <BackLink fallback="/products" />
      <div className="mt-4 grid gap-8 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {data.image_url || data.images.length > 0 ? (
            <ProductGallery
              title={data.title}
              imageUrl={data.image_url}
              images={data.images}
              className="max-h-[28rem]"
            />
          ) : (
            <div className="flex h-64 items-center justify-center rounded-2xl bg-sand-100 text-sand-500 sm:h-80">
              <Package className="h-16 w-16" aria-hidden="true" />
            </div>
          )}

          <div className="mt-6 flex flex-wrap items-start justify-between gap-3">
            {/* Owner-authored text carries its own direction — see BusinessCard. */}
            <h1 className="text-2xl sm:text-3xl" dir="auto">{data.title}</h1>
            {price ? (
              <Badge className="ltr-nums bg-sand-100 px-3 py-1.5 text-base font-bold text-brand-800">
                {price}
              </Badge>
            ) : null}
          </div>

          {/* A photo, a name and a price is the most passed-around thing this
              site has, and until now it was the one page with no way to pass
              it. The share text carries the price, because that is what makes
              a stranger open the link. */}
          <div className="mt-5 flex flex-wrap gap-2">
            {/* Only for something actually orderable: a product page reached
                while unavailable has nothing to add. */}
            {/* A shop with its own online store sells there: payment and
                delivery are the store's. Every other shop keeps the order
                request and WhatsApp. */}
            {data.buy_url ? (
              <Button asChild>
                <a href={data.buy_url} target="_blank" rel="noopener noreferrer">
                  <ShoppingBag className="h-5 w-5" aria-hidden="true" />
                  {t('products.buyOnline')}
                </a>
              </Button>
            ) : (
              <AddToCartButton
                target={{
                  businessSlug: data.business.slug,
                  businessName: data.business.name,
                  whatsapp: data.business.whatsapp,
                  phone: data.business.phone,
                }}
                line={{
                  itemId: data.id,
                  title: data.title,
                  price: data.price,
                  currency: data.currency,
                  imageUrl: data.image_url,
                  quantity: 1,
                }}
              />
            )}
            <ShareButton title={data.title} text={shareText} />
            <SocialShare text={shareText} />
            <FavouriteButton
              subject="PRODUCT"
              slug={data.slug}
              title={data.title}
              imageUrl={data.image_url}
            />
          </div>

          {data.description ? (
            <p className="mt-4 whitespace-pre-line leading-loose text-ink-700" dir="auto">
              {data.description}
            </p>
          ) : null}

          {hasProductFacts(data) ? (
            <section aria-labelledby="product-detail-heading" className="mt-6">
              <h2 id="product-detail-heading" className="mb-3 text-xl">
                {t('products.detailHeading')}
              </h2>
              <Card>
                <CardBody>
                  <ProductFacts item={data} />
                </CardBody>
              </Card>
            </section>
          ) : null}
        </div>

        <aside className="space-y-4">
          <Card>
            <CardBody className="space-y-4">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sand-100 text-brand-700">
                  <Store className="h-5 w-5" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <Link to={businessUrl} className="block truncate font-bold text-ink-900 hover:text-brand-700">
                    {data.business.name}
                  </Link>
                  {data.business.location ? (
                    <p className="text-sm text-ink-500">{data.business.location.name_ar}</p>
                  ) : null}
                  <DisplacedBadge place={data.business.displaced_from} className="mt-1" />
                </div>
              </div>

              <DeliveryInfo terms={data.business} />

              <Button asChild variant="outline" block>
                <Link to={businessUrl}>{t('products.viewBusinessCta')}</Link>
              </Button>

              {whatsapp ? (
                <Button asChild variant="whatsapp" block>
                  <a
                href={whatsapp}
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => publicBusinessApi.countContactClick(data.business.slug)}
              >
                    <MessageCircle className="h-5 w-5" aria-hidden="true" />
                    {t('business.whatsappCta')}
                  </a>
                </Button>
              ) : null}
              {phone ? (
                <Button asChild block>
                  <a href={phone} onClick={() => publicBusinessApi.countContactClick(data.business.slug)}>
                    <Phone className="h-5 w-5" aria-hidden="true" />
                    {t('business.callCta')}
                  </a>
                </Button>
              ) : null}
            </CardBody>
          </Card>

          <TrendingProducts excludeId={data.id} />
        </aside>
      </div>

      <RelatedProducts slug={data.slug} />
      <RelatedWorkshops
        category={(data.category ?? data.business.category)?.slug}
        location={data.business.location?.slug}
      />
    </article>
  )
}
