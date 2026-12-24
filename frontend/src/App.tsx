import { Suspense, lazy } from 'react'
import { Route, Routes } from 'react-router-dom'

import { AppLayout } from '@/components/layout/AppLayout'
import { InlineSpinner } from '@/components/ui/States'
import {
  RequireAdmin,
  RequireAuth,
  RequireListingOwner,
} from '@/features/auth/RouteGuards'
import { AboutPage } from '@/pages/AboutPage'
import { ArticleDetailPage } from '@/pages/ArticleDetailPage'
import { BlogPage } from '@/pages/BlogPage'
import { BrowsePage } from '@/pages/BrowsePage'
import { BusinessProfilePage } from '@/pages/BusinessProfilePage'
import { ContactPage } from '@/pages/ContactPage'
import { PartnerPage } from '@/pages/PartnerPage'
import { ServiceRequestPage } from '@/pages/ServiceRequestPage'
import { JobOfferPage } from '@/pages/JobOfferPage'
import { JobsHubPage } from '@/pages/JobsHubPage'
import { VacanciesPage } from '@/pages/VacanciesPage'
import { VacancyPage } from '@/pages/VacancyPage'
import { SouthMapPage } from '@/pages/SouthMapPage'
import { ActivitiesPage } from '@/pages/ActivitiesPage'
import { ActivityPage } from '@/pages/ActivityPage'
import { WorkshopPage } from '@/pages/WorkshopPage'
import { WorkshopsPage } from '@/pages/WorkshopsPage'
import { DirectoryPage } from '@/pages/DirectoryPage'
import { HomePage } from '@/pages/HomePage'
import { ForgotPasswordPage } from '@/pages/ForgotPasswordPage'
import { LoginPage } from '@/pages/LoginPage'
import { SignupPage } from '@/pages/SignupPage'
import { NewsPage } from '@/pages/NewsPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { OfferPage } from '@/pages/OfferPage'
import { ProductProfilePage } from '@/pages/ProductProfilePage'
import { ProductsDirectoryPage } from '@/pages/ProductsDirectoryPage'
import { LegacyTalentRedirect, TalentDirectoryPage } from '@/pages/TalentDirectoryPage'
import { TalentProfilePage } from '@/pages/TalentProfilePage'
import { isWorkSite } from '@/work/site'

/**
 * Public pages ship in the main bundle; the owner dashboard and admin area are
 * loaded on demand. Most visitors never sign in, and they should not pay to
 * download screens they will never open — this matters on mobile data.
 */
const AdminBusinessesPage = lazy(() =>
  import('@/pages/admin/AdminBusinessesPage').then((m) => ({ default: m.AdminBusinessesPage })),
)
const AdminCategoriesPage = lazy(() =>
  import('@/pages/admin/AdminCategoriesPage').then((m) => ({ default: m.AdminCategoriesPage })),
)
const AdminDashboardPage = lazy(() =>
  import('@/pages/admin/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage })),
)
const AdminFeedbackPage = lazy(() =>
  import('@/pages/admin/AdminFeedbackPage').then((m) => ({ default: m.AdminFeedbackPage })),
)
const AdminLayout = lazy(() =>
  import('@/pages/admin/AdminLayout').then((m) => ({ default: m.AdminLayout })),
)
const AdminLocationsPage = lazy(() =>
  import('@/pages/admin/AdminLocationsPage').then((m) => ({ default: m.AdminLocationsPage })),
)
const AdminLoginPage = lazy(() =>
  import('@/pages/admin/AdminLoginPage').then((m) => ({ default: m.AdminLoginPage })),
)
const AdminReviewPage = lazy(() =>
  import('@/pages/admin/AdminReviewPage').then((m) => ({ default: m.AdminReviewPage })),
)
const AdminEmployerRequestsPage = lazy(() =>
  import('@/pages/admin/AdminEmployerRequestsPage').then((m) => ({
    default: m.AdminEmployerRequestsPage,
  })),
)
const AdminTalentReviewPage = lazy(() =>
  import('@/pages/admin/AdminTalentReviewPage').then((m) => ({
    default: m.AdminTalentReviewPage,
  })),
)
const AdminTalentSkillsPage = lazy(() =>
  import('@/pages/admin/AdminTalentSkillsPage').then((m) => ({
    default: m.AdminTalentSkillsPage,
  })),
)
const AdminTalentsPage = lazy(() =>
  import('@/pages/admin/AdminTalentsPage').then((m) => ({ default: m.AdminTalentsPage })),
)
const AdminUserDetailPage = lazy(() =>
  import('@/pages/admin/AdminUserDetailPage').then((m) => ({ default: m.AdminUserDetailPage })),
)
const AdminUsersPage = lazy(() =>
  import('@/pages/admin/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage })),
)
const AdminPageCoversPage = lazy(() =>
  import('@/pages/admin/AdminPageCoversPage').then((m) => ({
    default: m.AdminPageCoversPage,
  })),
)
const AdminPagesPage = lazy(() =>
  import('@/pages/admin/AdminPagesPage').then((m) => ({ default: m.AdminPagesPage })),
)
const AdminShopifyPage = lazy(() =>
  import('@/pages/admin/AdminShopifyPage').then((m) => ({ default: m.AdminShopifyPage })),
)
const AdminApiPartnersPage = lazy(() =>
  import('@/pages/admin/AdminApiPartnersPage').then((m) => ({ default: m.AdminApiPartnersPage })),
)
const AdminPartnersPage = lazy(() =>
  import('@/pages/admin/AdminPartnersPage').then((m) => ({ default: m.AdminPartnersPage })),
)
const AdminSiteSettingsPage = lazy(() =>
  import('@/pages/admin/AdminSiteSettingsPage').then((m) => ({
    default: m.AdminSiteSettingsPage,
  })),
)
const AdminApplicationsPage = lazy(() =>
  import('@/pages/admin/AdminApplicationsPage').then((m) => ({
    default: m.AdminApplicationsPage,
  })),
)
const AdminTestimonialsPage = lazy(() =>
  import('@/pages/admin/AdminTestimonialsPage').then((m) => ({
    default: m.AdminTestimonialsPage,
  })),
)
const AdminServiceRequestsPage = lazy(() =>
  import('@/pages/admin/AdminServiceRequestsPage').then((m) => ({
    default: m.AdminServiceRequestsPage,
  })),
)
const AdminMapLocationsPage = lazy(() =>
  import('@/pages/admin/AdminMapLocationsPage').then((m) => ({
    default: m.AdminMapLocationsPage,
  })),
)
const AdminSetupMapPage = lazy(() =>
  import('@/pages/admin/AdminSetupMapPage').then((m) => ({ default: m.AdminSetupMapPage })),
)
const AdminContactedShopsPage = lazy(() =>
  import('@/pages/admin/AdminContactedShopsPage').then((m) => ({
    default: m.AdminContactedShopsPage,
  })),
)
const AdminProductsPage = lazy(() =>
  import('@/pages/admin/AdminProductsPage').then((m) => ({ default: m.AdminProductsPage })),
)
const AdminValidationsPage = lazy(() =>
  import('@/pages/admin/AdminValidationsPage').then((m) => ({
    default: m.AdminValidationsPage,
  })),
)
const AdminGrowthProgrammePage = lazy(() =>
  import('@/pages/admin/AdminGrowthProgrammePage').then((m) => ({
    default: m.AdminGrowthProgrammePage,
  })),
)
const AdminShopsWithoutProductsPage = lazy(() =>
  import('@/pages/admin/AdminShopsWithoutProductsPage').then((m) => ({
    default: m.AdminShopsWithoutProductsPage,
  })),
)
const AdminWorkshopsPage = lazy(() =>
  import('@/pages/admin/AdminWorkshopsPage').then((m) => ({ default: m.AdminWorkshopsPage })),
)
const AdminActivitiesPage = lazy(() =>
  import('@/pages/admin/AdminActivitiesPage').then((m) => ({ default: m.AdminActivitiesPage })),
)
const AdminCarouselPage = lazy(() =>
  import('@/pages/admin/AdminCarouselPage').then((m) => ({ default: m.AdminCarouselPage })),
)
const AdminArticlesPage = lazy(() =>
  import('@/pages/admin/AdminArticlesPage').then((m) => ({ default: m.AdminArticlesPage })),
)
const AccountPage = lazy(() =>
  import('@/pages/dashboard/AccountPage').then((m) => ({ default: m.AccountPage })),
)
const BusinessWizardPage = lazy(() =>
  import('@/pages/dashboard/BusinessWizardPage').then((m) => ({ default: m.BusinessWizardPage })),
)
const CartPage = lazy(() =>
  import('@/pages/CartPage').then((m) => ({ default: m.CartPage })),
)
const FavouritesPage = lazy(() =>
  import('@/pages/FavouritesPage').then((m) => ({ default: m.FavouritesPage })),
)
const DashboardPage = lazy(() =>
  import('@/pages/dashboard/DashboardPage').then((m) => ({ default: m.DashboardPage })),
)
const OrderPage = lazy(() =>
  import('@/pages/dashboard/OrderPage').then((m) => ({ default: m.OrderPage })),
)
const AdminStaffPage = lazy(() =>
  import('@/pages/admin/AdminStaffPage').then((m) => ({ default: m.AdminStaffPage })),
)
const AdminStoriesPage = lazy(() =>
  import('@/pages/admin/AdminStoriesPage').then((m) => ({ default: m.AdminStoriesPage })),
)
const AdminReelsPage = lazy(() =>
  import('@/pages/admin/AdminReelsPage').then((m) => ({ default: m.AdminReelsPage })),
)
const AdminJobOpeningsPage = lazy(() =>
  import('@/pages/admin/AdminJobOpeningsPage').then((m) => ({ default: m.AdminJobOpeningsPage })),
)
const AdminMenuPage = lazy(() =>
  import('@/pages/admin/AdminMenuPage').then((m) => ({ default: m.AdminMenuPage })),
)
const AdminHomeLayoutPage = lazy(() =>
  import('@/pages/admin/AdminHomeLayoutPage').then((m) => ({ default: m.AdminHomeLayoutPage })),
)
const AdminExportPage = lazy(() =>
  import('@/pages/admin/AdminExportPage').then((m) => ({ default: m.AdminExportPage })),
)
const AdminGrowthPage = lazy(() =>
  import('@/pages/admin/AdminGrowthPage').then((m) => ({ default: m.AdminGrowthPage })),
)
const AdminOrdersPage = lazy(() =>
  import('@/pages/admin/AdminOrdersPage').then((m) => ({ default: m.AdminOrdersPage })),
)
const EditBusinessPage = lazy(() =>
  import('@/pages/dashboard/EditBusinessPage').then((m) => ({ default: m.EditBusinessPage })),
)
const ItemsPage = lazy(() =>
  import('@/pages/dashboard/ItemsPage').then((m) => ({ default: m.ItemsPage })),
)
// The two application forms reuse the dashboard's own form components, so
// they carry the same weight; a visitor who never applies should not download
// them. `ChangePasswordPage` rides along for the same reason.
const ChangePasswordPage = lazy(() =>
  import('@/pages/ChangePasswordPage').then((m) => ({ default: m.ChangePasswordPage })),
)
const RegisterBusinessPage = lazy(() =>
  import('@/pages/RegisterBusinessPage').then((m) => ({ default: m.RegisterBusinessPage })),
)
const RegisterTalentPage = lazy(() =>
  import('@/pages/RegisterTalentPage').then((m) => ({ default: m.RegisterTalentPage })),
)

const TalentDashboardPage = lazy(() =>
  import('@/pages/dashboard/TalentDashboardPage').then((m) => ({
    default: m.TalentDashboardPage,
  })),
)

// Work.Janoubona is the same build opened on its own address (src/work):
// decided once, before any route renders, and loaded only when it is asked
// for so janoubona.net carries none of it.
const WorkApp = lazy(() => import('@/work/WorkApp').then((m) => ({ default: m.WorkApp })))
const WORK_SITE = isWorkSite()

export function App() {
  if (WORK_SITE) {
    return (
      <Suspense fallback={<InlineSpinner />}>
        <WorkApp />
      </Suspense>
    )
  }
  return (
    <Suspense fallback={<InlineSpinner />}>
      <Routes>
        <Route element={<AppLayout />}>
          {/* Public — no account required */}
          <Route index element={<HomePage />} />
          {/* The two halves of the homepage's one question, each a real page
              with a real URL: the choice used to swap two boxes in place, so
              it could not be linked, shared or stepped back out of. */}
          <Route path="offer" element={<OfferPage />} />
          <Route path="browse" element={<BrowsePage />} />
          <Route path="jobs-hub" element={<JobsHubPage />} />
          <Route path="businesses" element={<DirectoryPage />} />
          <Route path="business/:slug" element={<BusinessProfilePage />} />
          <Route path="products" element={<ProductsDirectoryPage />} />
          {/* The two goods doors' own pages -- see ProductsDirectoryPage. */}
          <Route path="products/local" element={<ProductsDirectoryPage fixedOrigin="LOCAL" />} />
          <Route
            path="products/imported"
            element={<ProductsDirectoryPage fixedOrigin="IMPORTED" />}
          />
          <Route path="cart" element={<CartPage />} />
          <Route path="favourites" element={<FavouritesPage />} />
          <Route path="product/:slug" element={<ProductProfilePage />} />
          <Route path="services" element={<TalentDirectoryPage kind="SERVICE" />} />
          <Route path="jobs" element={<TalentDirectoryPage kind="JOB_SEEKER" />} />
          {/* The one directory before the split: shared links land on services. */}
          <Route path="talent" element={<LegacyTalentRedirect />} />
          <Route path="talent/:slug" element={<TalentProfilePage />} />
          <Route path="news" element={<NewsPage />} />
          <Route path="blog" element={<BlogPage />} />
          <Route path="articles/:slug" element={<ArticleDetailPage />} />
          <Route path="about" element={<AboutPage />} />
          <Route path="contact" element={<ContactPage />} />
          <Route path="partner" element={<PartnerPage />} />
          <Route path="services/request" element={<ServiceRequestPage />} />
          <Route path="workshops" element={<WorkshopsPage />} />
          <Route path="workshops/:slug" element={<WorkshopPage />} />
          <Route path="activities" element={<ActivitiesPage />} />
          <Route path="map" element={<SouthMapPage />} />
          <Route path="activities/:slug" element={<ActivityPage />} />
          {/* The short link staff share on WhatsApp: no Arabic to be mangled. */}
          <Route path="a/:slug" element={<ActivityPage />} />
          <Route path="vacancies" element={<VacanciesPage />} />
          <Route path="vacancies/offer" element={<JobOfferPage />} />
          <Route path="vacancies/:slug" element={<VacancyPage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="forgot-password" element={<ForgotPasswordPage />} />
          <Route path="signup" element={<SignupPage />} />
          <Route path="admin/login" element={<AdminLoginPage />} />
          {/* Applying needs no account — it is how you get one. */}
          <Route path="register/business" element={<RegisterBusinessPage />} />
          <Route path="register/talent" element={<RegisterTalentPage />} />
          {/* Outside RequireAuth on purpose: that guard sends an account with
              an issued password *here*, so guarding this with it would loop. */}
          <Route path="change-password" element={<ChangePasswordPage />} />

          {/* Business owner */}
          <Route
            path="dashboard"
            element={
              <RequireAuth>
                <DashboardPage />
              </RequireAuth>
            }
          />
          <Route
            path="dashboard/account"
            element={
              <RequireAuth>
                <AccountPage />
              </RequireAuth>
            }
          />
          {/* The create forms refuse an administrator, who reviews listings
              rather than owning one; the API refuses it too. */}
          <Route
            path="dashboard/businesses/new"
            element={
              <RequireAuth>
                <RequireListingOwner>
                  <BusinessWizardPage />
                </RequireListingOwner>
              </RequireAuth>
            }
          />
          <Route
            path="dashboard/businesses/:id/edit"
            element={
              <RequireAuth>
                <EditBusinessPage />
              </RequireAuth>
            }
          />
          <Route
            path="dashboard/businesses/:id/items"
            element={
              <RequireAuth>
                <ItemsPage />
              </RequireAuth>
            }
          />
          {/* The link a customer sends the shop after ordering. */}
          <Route
            path="dashboard/orders/:id"
            element={
              <RequireAuth>
                <OrderPage />
              </RequireAuth>
            }
          />
          <Route
            path="dashboard/talent"
            element={
              <RequireAuth>
                <RequireListingOwner>
                  <TalentDashboardPage />
                </RequireListingOwner>
              </RequireAuth>
            }
          />

          {/* Administrator */}
          <Route
            path="admin"
            element={
              <RequireAdmin>
                <AdminLayout />
              </RequireAdmin>
            }
          >
            <Route index element={<AdminDashboardPage />} />
            <Route path="businesses" element={<AdminBusinessesPage />} />
            <Route path="businesses/:id" element={<AdminReviewPage />} />
            <Route path="talent" element={<AdminTalentsPage />} />
            <Route path="talent/:id" element={<AdminTalentReviewPage />} />
            <Route path="categories" element={<AdminCategoriesPage />} />
            <Route path="talent-skills" element={<AdminTalentSkillsPage />} />
            <Route path="locations" element={<AdminLocationsPage />} />
            <Route path="users" element={<AdminUsersPage />} />
            <Route path="applications" element={<AdminApplicationsPage />} />
            <Route path="orders" element={<AdminOrdersPage />} />
            <Route path="growth" element={<AdminGrowthPage />} />
            <Route path="export" element={<AdminExportPage />} />
            <Route path="setup-map" element={<AdminSetupMapPage />} />
            <Route path="staff" element={<AdminStaffPage />} />
            <Route path="home-layout" element={<AdminHomeLayoutPage />} />
            <Route path="menu" element={<AdminMenuPage />} />
            <Route path="reels" element={<AdminReelsPage />} />
            <Route path="stories" element={<AdminStoriesPage />} />
            <Route path="page-covers" element={<AdminPageCoversPage />} />
            <Route path="pages" element={<AdminPagesPage />} />
            <Route path="site-settings" element={<AdminSiteSettingsPage />} />
            <Route path="partners" element={<AdminPartnersPage />} />
            <Route path="shopify" element={<AdminShopifyPage />} />
            <Route path="api-partners" element={<AdminApiPartnersPage />} />
            <Route path="users/:id" element={<AdminUserDetailPage />} />
            <Route path="feedback" element={<AdminFeedbackPage />} />
            <Route path="testimonials" element={<AdminTestimonialsPage />} />
            <Route path="articles" element={<AdminArticlesPage />} />
            <Route path="products" element={<AdminProductsPage />} />
            <Route path="growth-programme" element={<AdminGrowthProgrammePage />} />
            <Route path="validations" element={<AdminValidationsPage />} />
            <Route path="shops-without-products" element={<AdminShopsWithoutProductsPage />} />
            <Route path="contacted-shops" element={<AdminContactedShopsPage />} />
            <Route path="map-locations" element={<AdminMapLocationsPage />} />
            <Route path="workshops" element={<AdminWorkshopsPage />} />
            <Route path="activities" element={<AdminActivitiesPage />} />
            <Route path="carousel" element={<AdminCarouselPage />} />
            <Route path="job-openings" element={<AdminJobOpeningsPage />} />
            <Route path="employer-requests" element={<AdminEmployerRequestsPage />} />
            <Route path="service-requests" element={<AdminServiceRequestsPage />} />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
