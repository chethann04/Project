import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Clock, Droplets, Play, Wrench } from 'lucide-react'
import { apiRequest, ApiError } from '@/services/api'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/components/ui/Toast'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  KpiCard,
  Modal,
  Skeleton,
} from '@/components/ui/Primitives'
import { formatDateTime } from '@/utils/formatters'
import type { HousekeepingTask } from '@/types'

export function HousekeepingPage() {
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [statusFilter, setStatusFilter] = useState('')
  const [issueTask, setIssueTask] = useState<HousekeepingTask | null>(null)
  const [issueType, setIssueType] = useState('')
  const [issueDesc, setIssueDesc] = useState('')

  const { data: tasks = [], isLoading, error, refetch } = useQuery({
    queryKey: ['housekeeping', statusFilter],
    queryFn: () =>
      apiRequest<HousekeepingTask[]>(`/housekeeping/tasks${statusFilter ? `?status=${statusFilter}` : ''}`),
    refetchInterval: 20000,
  })

  const startMutation = useMutation({
    mutationFn: (id: number) => apiRequest<HousekeepingTask>(`/housekeeping/tasks/${id}/start`, { method: 'POST' }),
    onSuccess: (t) => {
      queryClient.invalidateQueries({ queryKey: ['housekeeping'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      showToast(`Started sanitization for bed ${t.bed_code}`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to start task', 'error'),
  })

  const completeMutation = useMutation({
    mutationFn: (id: number) => apiRequest<HousekeepingTask>(`/housekeeping/tasks/${id}/complete`, { method: 'POST' }),
    onSuccess: (t) => {
      queryClient.invalidateQueries({ queryKey: ['housekeeping'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['available-beds'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(`Bed ${t.bed_code} sanitization complete! Marked Ready for Assignment.`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to complete task', 'error'),
  })

  const reportIssueMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/housekeeping/tasks/${issueTask!.id}/report-issue`, {
        method: 'POST',
        body: JSON.stringify({ issue_type: issueType, description: issueDesc, severity: 'Medium' }),
      }),
    onSuccess: () => {
      setIssueTask(null)
      setIssueType('')
      setIssueDesc('')
      queryClient.invalidateQueries({ queryKey: ['housekeeping'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      showToast('Maintenance issue reported; bed placed on hold.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to report issue', 'error'),
  })

  const pendingCnt = tasks.filter((t) => t.status === 'Pending').length
  const progressCnt = tasks.filter((t) => t.status === 'In Progress').length
  const completedCnt = tasks.filter((t) => t.status === 'Completed').length
  const overdueCnt = tasks.filter((t) => t.is_overdue).length

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard delayMs={0} title="Awaiting Cleaning" value={pendingCnt} icon={<Clock className="h-5 w-5" />} accentClass="bg-[#FFF7ED] text-[#9A3412]" />
        <KpiCard delayMs={50} title="In Progress" value={progressCnt} icon={<Droplets className="h-5 w-5" />} accentClass="bg-[#EFF6FF] text-[#007AFF]" />
        <KpiCard delayMs={100} title="Completed" value={completedCnt} icon={<CheckCircle2 className="h-5 w-5" />} accentClass="bg-[#F4FBF7] text-[#14532D]" />
        <KpiCard delayMs={150} title="Overdue Tasks" value={overdueCnt} icon={<AlertTriangle className="h-5 w-5" />} accentClass="bg-[#FEF2F2] text-[#991B1B]" />
      </div>

      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <h2 className="text-sm font-semibold text-[#111111]">Bed Sanitization & Preparation Queue</h2>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-full bg-[#F5F5F7] px-3.5 py-2 text-xs font-semibold text-[#111111]"
        >
          <option value="">All Tasks</option>
          <option value="Pending">Pending</option>
          <option value="In Progress">In Progress</option>
          <option value="Completed">Completed</option>
          <option value="Maintenance Hold">Maintenance Hold</option>
        </select>
      </Card>

      {isLoading ? (
        <Skeleton className="h-72" />
      ) : error ? (
        <ErrorBanner message="Unable to load housekeeping queue." onRetry={() => void refetch()} />
      ) : tasks.length === 0 ? (
        <EmptyState title="Queue is clear" description="No housekeeping tasks match the selected filter." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.06] bg-[#FAFAFA] text-[#71717A]">
                  <th className="px-5 py-3.5 font-semibold">Bed / Ward</th>
                  <th className="px-4 py-3.5 font-semibold">Cleaning Type</th>
                  <th className="px-4 py-3.5 font-semibold">Status</th>
                  <th className="px-4 py-3.5 font-semibold">Est. / Actual</th>
                  <th className="px-4 py-3.5 font-semibold">Assigned Staff</th>
                  <th className="px-4 py-3.5 font-semibold">Timestamps</th>
                  <th className="px-5 py-3.5 font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {tasks.map((t) => (
                  <tr key={t.id}>
                    <td className="px-5 py-3.5">
                      <div className="font-mono font-semibold text-[#111111]">{t.bed_code}</div>
                      <div className="text-[11px] text-[#71717A]">
                        {t.department_name} - {t.ward_name}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-medium text-[#111111]">{t.cleaning_type}</div>
                      <div className="text-[11px] text-[#71717A]">Category: {t.bed_category}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-wrap items-center gap-1">
                        <Badge
                          className={
                            t.status === 'Completed'
                              ? 'border-[#D1FAE5] bg-[#F4FBF7] text-[#14532D]'
                              : t.status === 'In Progress'
                                ? 'border-[#BFDBFE] bg-[#EFF6FF] text-[#1D4ED8]'
                                : t.status === 'Maintenance Hold'
                                  ? 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]'
                                  : 'border-[#FED7AA] bg-[#FFF7ED] text-[#9A3412]'
                          }
                        >
                          {t.status}
                        </Badge>
                        {t.is_overdue && (
                          <Badge className="border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]">Overdue</Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 tabular-nums">
                      {t.estimated_duration_minutes}m est
                      {t.actual_duration_minutes !== null && t.actual_duration_minutes !== undefined && (
                        <div className="font-semibold text-[#111111]">{t.actual_duration_minutes}m actual</div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-[#52525B]">{t.assigned_to_name || 'Unassigned'}</td>
                    <td className="px-4 py-3.5 text-[11px] tabular-nums text-[#71717A]">
                      <div>Created: {formatDateTime(t.created_at)}</div>
                      {t.completed_at && <div>Done: {formatDateTime(t.completed_at)}</div>}
                    </td>
                    <td className="px-5 py-3.5">
                      {hasPermission('housekeeping:manage') && t.status !== 'Completed' && t.status !== 'Maintenance Hold' && (
                        <div className="flex flex-wrap gap-1.5">
                          {t.status === 'Pending' && (
                            <Button size="sm" onClick={() => startMutation.mutate(t.id)}>
                              <Play className="h-3 w-3" /> Start
                            </Button>
                          )}
                          <Button size="sm" variant="secondary" onClick={() => completeMutation.mutate(t.id)}>
                            <CheckCircle2 className="h-3 w-3" /> Complete
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => setIssueTask(t)}>
                            <Wrench className="h-3 w-3" /> Issue
                          </Button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal open={Boolean(issueTask)} onClose={() => setIssueTask(null)} title="Report Sanitization / Maintenance Issue">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            reportIssueMutation.mutate()
          }}
          className="space-y-4 text-sm"
        >
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">Issue Type</label>
            <input
              required
              value={issueType}
              onChange={(e) => setIssueType(e.target.value)}
              placeholder="e.g. Plumbing leak / Electrical fault"
              className="mt-1 w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">Details</label>
            <textarea
              required
              rows={3}
              value={issueDesc}
              onChange={(e) => setIssueDesc(e.target.value)}
              className="mt-1 w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setIssueTask(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" disabled={reportIssueMutation.isPending}>
              Hold Bed & Report
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
