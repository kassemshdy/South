import { useMutation, useQueryClient } from '@tanstack/react-query'

import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { useToast } from '@/components/ui/Toast'
import { useT } from '@/i18n'
import { ApiError } from '@/services/api/client'
import { adminApi } from '@/services/api/endpoints'
import { queryKeys } from '@/services/api/queryKeys'
import type { AdminBusiness } from '@/types/api'

import { DeliveryForm, type DeliveryPayload } from './DeliveryForm'

/** Staff set a shop's delivery terms on its behalf (22 Dec 2026). */
export function AdminDeliveryCard({ business }: { business: AdminBusiness }) {
  const t = useT()
  const toast = useToast()
  const queryClient = useQueryClient()
  const save = useMutation({
    mutationFn: (payload: DeliveryPayload) => adminApi.setBusinessDelivery(business.id, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.adminBusiness(business.id) })
      toast.success(t('edit.saved'))
    },
    onError: (error) =>
      toast.error(t('edit.saveFailed'), error instanceof ApiError ? error.message : undefined),
  })
  return (
    <Card>
      <CardHeader>
        <h2 className="font-bold">{t('delivery.heading')}</h2>
      </CardHeader>
      <CardBody>
        <DeliveryForm
          key={business.id}
          terms={business}
          pending={save.isPending}
          submitLabel={t('edit.saveChanges')}
          onSubmit={(payload) => save.mutate(payload)}
        />
      </CardBody>
    </Card>
  )
}
