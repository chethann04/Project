import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ClipboardCheck } from 'lucide-react'
import { apiRequest, ApiError } from '@/services/api'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/components/ui/Toast'
import { Badge, Button, Card, EmptyState, ErrorBanner, Skeleton } from '@/components/ui/Primitives'
import { formatDateTime } from '@/utils/formatters'
import type { DischargeRecord } from '@/types'

export function DischargesPage() {
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()
  const [statusFilter, setStatusFilter] = useState('')

  const { data: discharges = [], isLoading, error, refetch } = useQuery({
    queryKey: ['discharges', statusFilter],
    queryFn: () =>
      apiRequest<DischargeRecord[]>(`/discharges${statusFilter ? `?status=${statusFilter}` : ''}`),
  })

  const approveMutation = useMutation({
    mutationFn: (id: number) =>
      apiRequest<DischargeRecord>(`/discharges/${id}/approve?complete_now=true`, { method: 'POST' }),
    onSuccess: (rec) => {
      queryClient.invalidateQueries({ queryKey: ['discharges'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['housekeeping'] })
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(`Discharge approved for ${rec.patient_name}. Bed moved to Awaiting Cleaning.`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Approval failed', 'error'),
  })

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div>
          <h2 className="text-sm font-semibold text-[#0F172A]">Discharge Workflow & Prediction Variance</h2>
          <p className="text-xs text-[#64748B]">
            Authorized clinicians approve discharge; completed discharges automatically queue beds for housekeeping sanitization.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-full bg-[#F7F8FC] px-3.5 py-2 text-xs font-semibold text-[#0F172A]"
        >
          <option value="">All Statuses</option>
          <option value="Pending Approval">Pending Approval</option>
          <option value="Approved">Approved</option>
          <option value="Completed">Completed</option>
        </select>
      </Card>

      {isLoading ? (
        <Skeleton className="h-80" />
      ) : error ? (
        <ErrorBanner message="Failed to load discharge records." onRetry={() => void refetch()} />
      ) : discharges.length === 0 ? (
        <EmptyState title="No discharge records" description="Initiate discharges from a patient record to manage approvals here." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#64748B]">
                  <th className="px-5 py-3.5 font-semibold">Patient</th>
                  <th className="px-4 py-3.5 font-semibold">Bed / Dept</th>
                  <th className="px-4 py-3.5 font-semibold">Status</th>
                  <th className="px-4 py-3.5 font-semibold">Predicted Discharge</th>
                  <th className="px-4 py-3.5 font-semibold">Actual Discharge</th>
                  <th className="px-4 py-3.5 font-semibold">Variance</th>
                  <th className="px-5 py-3.5 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9]">
                {discharges.map((d) => (
                  <tr key={d.id}>
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-[#0F172A]">{d.patient_name}</div>
                      <div className="text-[11px] text-[#64748B]">{d.mrn}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="font-mono font-semibold text-[#4F46E5]">{d.bed_code || '-'}</span>
                      <div className="text-[11px] text-[#64748B]">{d.department_name}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <Badge
                        className={
                          d.status === 'Completed'
                            ? 'border-[#A7F3D0] bg-[#ECFDF5] text-[#047857]'
                            : 'border-[#FED7AA] bg-[#FFF7ED] text-[#C2410C]'
                        }
                      >
                        {d.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 tabular-nums">{formatDateTime(d.predicted_discharge_at)}</td>
                    <td className="px-4 py-3.5 tabular-nums">{formatDateTime(d.actual_discharge_at)}</td>
                    <td className="px-4 py-3.5 font-mono">
                      {d.variance_hours !== null && d.variance_hours !== undefined
                        ? `${d.variance_hours > 0 ? '+' : ''}${d.variance_hours}h`
                        : '-'}
                    </td>
                    <td className="px-5 py-3.5">
                      {d.status !== 'Completed' ? (
                        hasPermission('discharge:approve') ? (
                          <Button
                            size="sm"
                            disabled={approveMutation.isPending}
                            onClick={() => approveMutation.mutate(d.id)}
                          >
                            <ClipboardCheck className="h-3.5 w-3.5" /> Approve & Complete
                          </Button>
                        ) : (
                          <span className="text-[11px] text-[#64748B]">Doctor approval required</span>
                        )
                      ) : (
                        <span className="inline-flex items-center gap-1 font-semibold text-[#047857]">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Done
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}
