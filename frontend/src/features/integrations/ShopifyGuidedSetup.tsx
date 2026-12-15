import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, Check, Copy, ExternalLink, KeyRound } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import { useT } from "@/i18n";
import { ApiError } from "@/services/api/client";
import { adminApi } from "@/services/api/endpoints";
import type { ShopifyAppSetup } from "@/types/api";

const DEV_DASHBOARD_URL = "https://dev.shopify.com/dashboard";
const PARTNERS_URL = "https://partners.shopify.com";

/**
 * The store's own Shopify app, step by step (one app per store, the owners'
 * decision of 21 Nov 2026). Shopify offers no API to create a store, choose
 * an app's distribution or approve an install, so those stay with a person;
 * everything else is written out here to copy, and the app's client id and
 * secret go straight to the connector instead of through its operator page.
 * The secret is never stored by this application.
 */
export function ShopifyGuidedSetup({
  businessId,
  businessName,
  shop,
  setup,
}: {
  businessId: string;
  businessName: string;
  shop: string;
  setup: ShopifyAppSetup;
}) {
  const t = useT();
  const toast = useToast();
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  const [saved, setSaved] = useState<string | null>(null);
  const appName = `Janoubona - ${businessName}`.slice(0, 120);

  const register = useMutation({
    mutationFn: () =>
      adminApi.shopifyApp(businessId, {
        shop: shop.trim(),
        name: appName,
        client_id: clientId.trim(),
        secret: secret.trim(),
      }),
    onSuccess: (app) => {
      setSaved(app.client_id);
      setSecret("");
      toast.success(t("shopify.guide.appSaved"));
    },
    onError: (error) =>
      toast.error(
        error instanceof ApiError ? error.message : t("states.errorFallback"),
      ),
  });

  // Not a form: the guide sits inside the card's connect form, and a nested
  // form is dropped by the browser, so its submit button connected the store
  // instead of saving the app.
  const ready = Boolean(shop.trim() && clientId.trim() && secret.trim());
  const save = () => {
    if (ready && !register.isPending) register.mutate();
  };

  return (
    <div className="space-y-4 rounded-xl border border-ink-100 p-4">
      <p className="font-semibold text-ink-900">{t("shopify.guide.title")}</p>

      <ol className="space-y-4 text-sm text-ink-700">
        <li className="space-y-2">
          <p>{t("shopify.guide.step1")}</p>
          {/* Shopify creates a Lebanese store in LBP, and a product is never
              converted: forgetting this sends nothing. */}
          <p
            role="note"
            className="flex items-start gap-2 rounded-lg border border-clay-200 bg-clay-50 p-2 font-semibold text-clay-800"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {t("shopify.guide.currencyReminder")}
          </p>
        </li>

        <li className="space-y-2">
          <p>{t("shopify.guide.step2")}</p>
          <CopyRow label={t("shopify.guide.appName")} value={appName} />
          <CopyRow label={t("shopify.guide.appUrl")} value={setup.app_url} />
          <CopyRow
            label={t("shopify.guide.redirectUrl")}
            value={setup.redirect_url}
          />
          <CopyRow label={t("shopify.guide.scopes")} value={setup.scopes} />
          <Button asChild variant="outline" size="sm">
            <a href={DEV_DASHBOARD_URL} target="_blank" rel="noopener noreferrer">
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              {t("shopify.guide.openDevDashboard")}
            </a>
          </Button>
          <div
            className="space-y-2"
            onKeyDown={(event) => {
              // Enter in these fields would otherwise submit the connect form.
              if (event.key === "Enter") {
                event.preventDefault();
                save();
              }
            }}
          >
            <Field label={t("shopify.guide.clientId")}>
              {(field) => (
                <Input
                  {...field}
                  dir="ltr"
                  autoComplete="off"
                  spellCheck={false}
                  value={clientId}
                  onChange={(event) => setClientId(event.target.value)}
                />
              )}
            </Field>
            <Field label={t("shopify.guide.secret")}>
              {(field) => (
                <Input
                  {...field}
                  dir="ltr"
                  type="password"
                  autoComplete="off"
                  value={secret}
                  onChange={(event) => setSecret(event.target.value)}
                />
              )}
            </Field>
            {!shop.trim() ? (
              <p className="text-clay-700">{t("shopify.guide.needShop")}</p>
            ) : null}
            <Button
              type="button"
              size="sm"
              onClick={save}
              disabled={register.isPending || !ready}
            >
              <KeyRound className="h-4 w-4" aria-hidden="true" />
              {t("shopify.guide.saveApp")}
            </Button>
            {saved ? (
              <p className="flex items-center gap-1 text-brand-800">
                <Check className="h-4 w-4" aria-hidden="true" />
                <span dir="ltr">{saved}</span>
              </p>
            ) : null}
          </div>
        </li>

        <li className="space-y-2">
          <p>{t("shopify.guide.step3")}</p>
          {setup.outbound_ips.length > 0 ? (
            <CopyRow
              label={t("shopify.guide.ips")}
              value={setup.outbound_ips.join("\n")}
            />
          ) : null}
          <p className="text-ink-500">{t("shopify.guide.yallaIps")}</p>
          <Button asChild variant="outline" size="sm">
            <a href={PARTNERS_URL} target="_blank" rel="noopener noreferrer">
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              {t("shopify.guide.openPartners")}
            </a>
          </Button>
        </li>

        <li>{t("shopify.guide.step4")}</li>
      </ol>
    </div>
  );
}

function CopyRow({ label, value }: { label: string; value: string }) {
  const t = useT();
  const toast = useToast();
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // No clipboard permission: the value is on screen and selectable.
      toast.error(t("shopify.guide.copyFailed"));
    }
  };
  return (
    <div className="rounded-lg bg-sand-50 p-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-ink-500">{label}</span>
        <Button type="button" variant="ghost" size="sm" onClick={() => void copy()}>
          {copied ? (
            <Check className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Copy className="h-4 w-4" aria-hidden="true" />
          )}
          {copied ? t("shopify.guide.copied") : t("shopify.guide.copy")}
        </Button>
      </div>
      <code
        dir="ltr"
        className="block select-all whitespace-pre-wrap break-all text-xs text-ink-800"
      >
        {value}
      </code>
    </div>
  );
}
