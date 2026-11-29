"""Application configuration, sourced exclusively from the environment."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# staging is production-hardened, with one deliberate relaxation: it may carry
# a known password for the demo accounts so a deployed build can be signed into
# without an administrator issuing credentials by hand.
Environment = Literal["development", "test", "staging", "production"]


# The default Content-Security-Policy. Built from the frontend's actual
# dependencies rather than a generic template:
#   - script-src: the SPA bundle (self) and the three tags loaded by URL --
#     Turnstile, Google Tag Manager, Clarity. Clarity's tag at www.clarity.ms
#     only loads the recorder, which comes from scripts.clarity.ms; without
#     that host the tag loaded and recorded nothing. No 'unsafe-inline'.
#   - connect-src: the API (self) and the beacons those tags talk to, plus the
#     Sentry ingest host. A blocked beacon degrades analytics, never the site.
#   - frame-src: Turnstile's challenge iframe, the YouTube/Maps embeds,
#     Instagram's player for the home page's reels, and TikTok's and
#     Facebook's players for a services provider's work videos (12 Nov 2026).
#   - img-src: self and data: URIs, plus https: so remote thumbnails render,
#     and blob: for the preview of a photo picked for upload, which is shown
#     from the browser's own copy before it is sent. Without it every upload
#     form showed an empty box, and owners re-submitted thinking it had failed.
#   - style-src: 'unsafe-inline' because component inline styles need it; this
#     does not weaken script protection.
#   - object-src/base-uri/frame-ancestors/form-action: lock down plugin
#     embedding, base-tag hijacking, framing (clickjacking) and form exfil.
DEFAULT_CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "base-uri 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
        "img-src 'self' data: blob: https:",
        "font-src 'self' data:",
        "style-src 'self' 'unsafe-inline'",
        (
            "script-src 'self' https://challenges.cloudflare.com "
            "https://www.googletagmanager.com https://www.clarity.ms "
            "https://scripts.clarity.ms"
        ),
        (
            "connect-src 'self' https://www.google-analytics.com "
            "https://*.google-analytics.com https://*.clarity.ms "
            "https://*.ingest.sentry.io https://*.ingest.de.sentry.io"
        ),
        (
            "frame-src https://challenges.cloudflare.com "
            "https://www.youtube-nocookie.com https://www.youtube.com "
            "https://www.google.com https://maps.google.com "
            "https://www.instagram.com https://www.tiktok.com https://www.facebook.com"
        ),
    )
)


class Settings(BaseSettings):
    """Runtime settings.

    Every value has a development-friendly default *except* the ones that would
    be dangerous to default in production; those are validated on startup by
    :meth:`enforce_production_safety`.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- General -----------------------------------------------------------
    app_env: Environment = "development"
    debug: bool = False
    log_level: str = "INFO"
    # Public origin of the deployed site; used for canonical URLs and sitemaps.
    public_base_url: str = "http://localhost:5173"

    # --- Public read cache (app.core.cache) ---------------------------------
    # Seconds an anonymous public read is served from memory; 0 turns it off.
    public_cache_seconds: int = 60
    # Shared by the worker processes in one container, so a write in one
    # empties the others' memory too.
    public_cache_version_file: str = "/tmp/south-public-cache-version"

    # --- Database ----------------------------------------------------------
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/south_dev"
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_echo: bool = False

    # --- Security ----------------------------------------------------------
    secret_key: str = "dev-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 60 * 24 * 14  # 14 days
    # NoDecode: the value is a comma-separated string in .env, not JSON, so
    # the validator below does the parsing instead of pydantic-settings.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # How many reverse proxies the app sits behind, i.e. how many entries at
    # the *right* of ``X-Forwarded-For`` were appended by infrastructure we
    # trust. The client's real address is the entry that many places from the
    # right; everything to its left is client-supplied and forgeable, so it is
    # never read. See ``get_client_ip``.
    #
    # 1 is correct for a single trusted proxy and for the test client (which
    # sends one entry). The deployed topology is Railway's edge in front of the
    # Caddy ``web`` service in front of the API -- two hops -- so ``api`` and
    # ``api-develop`` must set ``TRUSTED_PROXY_HOPS=2``. Getting this wrong does
    # not expose data: too low lets a caller spoof its rate-limit identity, too
    # high keys every caller to a proxy address and over-limits them. Confirm
    # the value by logging one request's ``X-Forwarded-For`` on the deployment.
    trusted_proxy_hops: int = 1

    # Content-Security-Policy served with the API and the SPA it renders. A
    # deliberately explicit allowlist: 'self' plus exactly the third-party
    # origins the frontend loads by URL (Turnstile, Google Tag Manager,
    # Clarity, Sentry ingest, YouTube and Maps embeds). No 'unsafe-inline' for
    # scripts -- the Vite production bundle ships none, and index.html carries
    # only the module entry point -- so an injected <script> is refused even if
    # something upstream failed to escape it. Overridable per environment for
    # when an integration's host changes. Unset, this default applies; set to
    # an empty value, no CSP is sent at all.
    content_security_policy: str | None = DEFAULT_CONTENT_SECURITY_POLICY

    # Testimonial submission is an unauthenticated write of free text, so the
    # limits are part of the design rather than a later hardening pass. Two
    # rules, because they stop different things: per-IP stops one person
    # spraying the directory, per-business stops one listing being buried in
    # submissions its owner then has to wade through.
    testimonial_per_ip_limit: int = 5
    testimonial_per_ip_window_seconds: int = 3600
    testimonial_per_business_limit: int = 20
    testimonial_per_business_window_seconds: int = 86400

    # Same two-rule shape as testimonials, and for the same reason: one
    # sender spraying the directory and one listing being buried are
    # different problems. Orders are allowed to be more frequent per
    # address, because a household or a shared connection ordering twice is
    # ordinary.
    order_per_ip_limit: int = 10
    order_per_ip_window_seconds: int = 3600
    order_per_business_limit: int = 40
    order_per_business_window_seconds: int = 86400

    # Asking a talent profile for a piece of work. Its own numbers rather
    # than the order ones, because the shape of the traffic is different: a
    # commissioned job is a considered request, not something the same
    # household sends twice in an afternoon, so the per-address allowance is
    # lower and the per-profile one much lower -- one person receiving forty
    # job enquiries a day is a flood, where a shop receiving forty orders is
    # a good day.
    service_request_per_ip_limit: int = 5
    service_request_per_ip_window_seconds: int = 3600
    service_request_per_profile_limit: int = 15
    service_request_per_profile_window_seconds: int = 86400

    # The partner form (round 3): a considered offer, not something one
    # person sends repeatedly, so a low allowance per address and a ceiling
    # for the whole site.
    partner_per_ip_limit: int = 3
    partner_per_ip_window_seconds: int = 3600
    partner_per_day_limit: int = 100

    # Password sign-in: the guess budget for one identifier — the phone
    # number or the email address as typed. Low, because a person signing in
    # knows their password and a person who does not is guessing. Keyed on the
    # identifier rather than the caller's IP, because the identifier is what
    # an attacker works through: an IP limit alone lets one host walk a list
    # of numbers, and lets a shared connection lock out a whole village.
    # See AuthService.login.
    password_login_limit: int = 10
    password_login_window_seconds: int = 900

    # --- Human verification ------------------------------------------------
    # Cloudflare Turnstile. Unset means the public forms are not captcha
    # protected at all — see app/core/captcha.py for why that is the chosen
    # behaviour rather than a failure.
    turnstile_secret_key: str | None = None

    # --- Public registration ----------------------------------------------
    # Anonymous, so rate limited on the same pattern as testimonials: per
    # address first, then per day across the whole site, so one rotating
    # sender cannot bury the review queue.
    registration_per_ip_limit: int = 3
    registration_per_ip_window_seconds: int = 3600
    registration_per_day_limit: int = 100
    registration_per_day_window_seconds: int = 86400

    # --- Storage -----------------------------------------------------------
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_dir: str = "var/media"
    # Path prefix the API serves local media from.
    storage_public_prefix: str = "/media"
    max_upload_bytes: int = 5 * 1024 * 1024
    max_gallery_images: int = 10
    # Identity documents run larger than the image cap above (PDFs, scans).
    max_verification_doc_bytes: int = 10 * 1024 * 1024
    # A bug screenshot or a photo of a printed receipt runs larger than a
    # listing image but doesn't need PDF's headroom, so this gets its own cap
    # rather than reusing either.
    max_feedback_attachment_bytes: int = 8 * 1024 * 1024
    max_feedback_attachments_per_ticket: int = 8
    # A business's own papers — commercial register, licence, permit. Same
    # formats and same cap as an identity document, because it is the same
    # kind of artefact: a scan or a PDF a reviewer reads once.
    max_business_documents: int = 6

    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_public_base_url: str | None = None
    # Railway buckets want virtual-hosted URLs (bucket.endpoint); boto3's
    # "auto" can pick path-style for a custom endpoint, so it is settable.
    s3_addressing_style: Literal["auto", "virtual", "path"] = "auto"

    # An off-site copy of the bucket, database backups included, in another
    # bucket (Amazon S3); only adds, never deletes. See
    # app/services/media_replica.py. Unset bucket: nothing is copied. The
    # endpoint stays unset for AWS itself.
    replica_s3_bucket: str | None = None
    replica_s3_region: str | None = None
    replica_s3_endpoint_url: str | None = None
    replica_s3_access_key_id: str | None = None
    replica_s3_secret_access_key: str | None = None
    replica_interval_hours: int = 3

    # A second copy of the bucket, private files and database dumps included,
    # in a Google Drive folder shared with a service account (the owners'
    # decision, 13 Nov 2026); only adds, never deletes. See
    # app/services/drive_replica.py. Both unset: nothing is copied. The key
    # is the service account's JSON, raw or base64; never commit it.
    gdrive_folder_id: str | None = None
    gdrive_service_account_json: str | None = None
    gdrive_interval_hours: int = 6
    # Or, instead of a service account, the admin panel's «Connect Google
    # Drive» button (app/services/gdrive_oauth.py): an OAuth client of type
    # "Web application" whose redirect URI is
    # <PUBLIC_BASE_URL>/api/integrations/gdrive/callback.
    gdrive_oauth_client_id: str | None = None
    gdrive_oauth_client_secret: str | None = None

    # Hours between the API's own database backups to the bucket (see
    # app/services/db_backup.py); 0 turns them off. Production only: a
    # development database is not worth a copy a day.
    db_backup_interval_hours: int = 24

    # A one-time restore of a ``backups/db/`` dump from this site's own bucket
    # into its database, at boot, before migrations (app/services/db_restore.py,
    # moving the site to another Railway account, 27 Nov 2026). Both must name
    # the same key -- the second is a typo guard -- and a marker in the bucket
    # keeps a later boot with them still set from restoring again.
    restore_db_key: str | None = None
    restore_db_confirm: str | None = None

    # --- Admin bootstrap ---------------------------------------------------
    admin_email: str | None = "admin@example.com"
    # No default. A default password in a public repository is everybody's
    # password, so a deployed process refuses to start without a real one --
    # see ``enforce_production_safety``. Locally, set it in ``backend/.env``.
    admin_password: str | None = None
    # Falls back to a translated default in the seed script when unset.
    admin_display_name: str | None = None
    # The password the seed script puts on the demo owner accounts. Sign-in is
    # by password now, so without this nobody can open a seeded listing's
    # dashboard without an administrator issuing credentials first — which is
    # correct for real accounts and useless for a demo or an end-to-end run.
    # Refused in production below: these accounts are in the repository, so
    # their password would be too.
    seed_owner_password: str | None = None

    # --- Error tracking ----------------------------------------------------
    # Unset locally: without a DSN the SDK is never initialised at all, so a
    # developer's tracebacks stay on their own machine.
    sentry_dsn: str | None = None

    # --- SMS (bestsmsbulk.com) ----------------------------------------------
    # Staff text a shop owner's account number from the admin screens (the
    # owners' request, 9 Nov 2026). All three unset or any one missing means
    # no SMS button anywhere and nothing sent. The key and secret are from
    # the account's "API Keys & Secrets" page and live in Railway only; the
    # sender id must be one the provider approved for the account.
    bestsms_api_key: str | None = None
    bestsms_api_secret: str | None = None
    bestsms_sender_id: str | None = None

    # --- Social follower counts (Apify) ---------------------------------------
    # Instagram and Facebook follower counts of each shop's own pages, read
    # once a day through Apify's ready-made scrapers (the owners' request,
    # 9 Nov 2026). Unset means nothing is fetched. A Railway secret.
    apify_token: str | None = None
    followers_refresh_hours: int = 24

    # --- Telegram archive --------------------------------------------------
    # Every save a user makes, posted to a Telegram chat with any files
    # attached (app/services/telegram_archive.py). Both unset means nothing
    # is sent; the token is a secret, set as a Railway variable only.
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    # Off: messages carry the details and say how many files there are.
    # On: photos, ID scans, CVs and papers are attached as well.
    telegram_send_files: bool = False
    # A Telegram username (without the @) mentioned on a new support ticket
    # and on a ticket waiting for approval, so it reaches that person rather
    # than sitting among the rest; empty mentions nobody.
    telegram_mention: str = ""
    # The owner's own chat with the bot (a numeric id, not a username: a bot
    # cannot message someone by name, and only after they have pressed Start
    # on it). When set, a ticket waiting for approval goes there instead of
    # the group (the owners' request, 2 Nov 2026). Empty: the group.
    telegram_owner_chat_id: str = ""
    # Hours between copies of the database sent to the same chat as a plain
    # .sql file, without password hashes (app/services/telegram_db_backup.py);
    # every 3, the owners' choice of 31 Oct 2026; 0 turns them off.
    # Production only, and only with the two above set.
    telegram_db_backup_hours: int = 3

    # --- Triage routine trigger --------------------------------------------
    # The scheduled triage routine's API trigger (app/services/triage_trigger.py):
    # moving a ticket to To do or Approved starts a run at once instead of at
    # the next scheduled one. Both come from the routine's settings on
    # claude.ai; the token is a secret, set as a Railway variable only. Both
    # unset means nothing is called.
    claude_triage_fire_url: str | None = None
    claude_triage_token: str | None = None
    # Fraction of requests traced. Performance data is far higher volume than
    # errors, so this stays low by default and is tuned per environment.
    sentry_traces_sample_rate: float = 0.0
    # Ties an error to the deploy that introduced it. Railway exposes the
    # commit as RAILWAY_GIT_COMMIT_SHA; map it to this in the service config.
    sentry_release: str | None = None

    # --- Third-party commerce (docs/COMMERCE.md) ---------------------------
    # Each shop sells through its own Shopify store, run by the shared
    # Shopify Connector service (its own repository). Janoubona holds no
    # Shopify or Cloudflare credential: only this site's key to the
    # connector and the secret its webhooks are signed with. All unset means
    # no Connect button and every Shopify route answers 404.
    connector_url: str | None = None
    connector_api_key: str | None = None
    connector_webhook_secret: str | None = None
    # Seconds between passes of the outbox worker that pushes products.
    integration_outbox_poll_seconds: int = 15

    # Read-only feed of stores and products for partners (Yalla Pay,
    # AdsTalk), per API key. See docs/PARTNER_API.md.
    partner_api_per_key_limit: int = 600
    partner_api_per_key_window_seconds: int = 3600

    # --- Frontend serving --------------------------------------------------
    # When set, the API also serves the built SPA from this directory and
    # injects per-business SEO tags into index.html.
    frontend_dist_dir: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_staging(self) -> bool:
        return self.app_env == "staging"

    @property
    def sms_enabled(self) -> bool:
        return bool(self.bestsms_api_key and self.bestsms_api_secret and self.bestsms_sender_id)

    @property
    def connector_enabled(self) -> bool:
        return bool(
            self.connector_url and self.connector_api_key and self.connector_webhook_secret
        )

    @property
    def is_hardened(self) -> bool:
        """Environments that must pass the production safety checks."""
        return self.app_env in ("staging", "production")

    def enforce_production_safety(self) -> None:
        """Refuse to boot a deployed process with development shortcuts.

        Applies to staging as well as production. The single difference is
        ``seed_owner_password``: staging may set one so the demo accounts can
        be signed into, production may never, because a password shared in a
        repository is not a password.
        """
        if not self.is_hardened:
            return

        problems: list[str] = []
        if self.secret_key == "dev-insecure-secret-change-me":
            problems.append("SECRET_KEY must be set to a strong random value")
        # The admin password is re-applied to the administrator on every
        # deploy, so this is also what rotates one that was ever the old
        # published default: a deploy with a real value replaces the hash.
        if not self.admin_password:
            problems.append("ADMIN_PASSWORD must be set to a strong password")
        elif self.admin_password in PUBLISHED_ADMIN_PASSWORDS:
            problems.append(
                "ADMIN_PASSWORD is a default published in this repository; "
                "set a strong password of your own"
            )
        if self.seed_owner_password and self.is_production:
            problems.append(
                "SEED_OWNER_PASSWORD is not allowed in production; "
                "issue credentials per account instead"
            )
        if self.storage_backend == "s3" and not self.s3_bucket:
            problems.append("S3_BUCKET is required when STORAGE_BACKEND=s3")
        if self.debug:
            problems.append("DEBUG must be false in production")
        if self.connector_url and not self.connector_enabled:
            problems.append(
                "CONNECTOR_URL needs CONNECTOR_API_KEY and CONNECTOR_WEBHOOK_SECRET"
            )
        if self.connector_url and not self.connector_url.startswith("https://"):
            problems.append("CONNECTOR_URL must be https")

        if problems:
            raise RuntimeError(
                "Unsafe production configuration:\n  - " + "\n  - ".join(problems)
            )


#: Admin passwords this repository has shipped as defaults at some point. They
#: are readable in its public history, so a deployed process refuses them even
#: though no current file sets one.
PUBLISHED_ADMIN_PASSWORDS: frozenset[str] = frozenset({"ChangeMe!123"})


@lru_cache
def get_settings() -> Settings:
    return Settings()
