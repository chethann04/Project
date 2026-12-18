import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LayoutGrid, List, Plus, Search, Wrench } from 'lucide-react'
import { apiRequest, ApiError } from '@/services/api'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/components/ui/Toast'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Modal,
  Skeleton,
  SlideOverPanel,
} from '@/components/ui/Primitives'
import { BedStatusCard } from '@/components/ui/BedStatusCard'
import { formatDateTime, getBedStatusStyle } from '@/utils/formatters'
import type { Bed, Department, Room, Ward } from '@/types'

const BED_STATUSES = [
  'Available',
  'Occupied',
  'Discharge Pending',
  'Awaiting Cleaning',
  'Cleaning in Progress',
  'Ready for Assignment',
  'Under Maintenance',
  'Reserved',
]

export function BedsPage() {
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [viewMode, setViewMode] = useState<'grid' | 'table'>('grid')
  const [deptFilter, setDeptFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')
  const [selectedBed, setSelectedBed] = useState<Bed | null>(null)
  const [addOpen, setAddOpen] = useState(false)
  const [maintOpen, setMaintOpen] = useState(false)

  const [newBedCode, setNewBedCode] = useState('')
  const [newBedDept, setNewBedDept] = useState('')
  const [newBedWard, setNewBedWard] = useState('')
  const [newBedRoom, setNewBedRoom] = useState('')
  const [newBedCat, setNewBedCat] = useState('Standard')
  const [maintIssue, setMaintIssue] = useState('')
  const [maintDesc, setMaintDesc] = useState('')
  const [maintSeverity, setMaintSeverity] = useState('Medium')

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const { data: wards = [] } = useQuery({
    queryKey: ['wards', newBedDept],
    queryFn: () => apiRequest<Ward[]>(`/wards${newBedDept ? `?department_id=${newBedDept}` : ''}`),
  })

  const { data: rooms = [] } = useQuery({
    queryKey: ['rooms', newBedWard],
    queryFn: () => apiRequest<Room[]>(`/rooms${newBedWard ? `?ward_id=${newBedWard}` : ''}`),
    enabled: Boolean(newBedWard),
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['beds', deptFilter, statusFilter, search],
    queryFn: () => {
      const params = new URLSearchParams({ page_size: '120' })
      if (deptFilter) params.set('department_id', deptFilter)
      if (statusFilter) params.set('status', statusFilter)
      if (search) params.set('search', search)
      return apiRequest<{ items: Bed[]; total: number }>(`/beds?${params.toString()}`)
    },
  })

  const { data: bedHistory = [] } = useQuery({
    queryKey: ['bed-history', selectedBed?.id],
    queryFn: () =>
      apiRequest<Array<{ id: number; previous_status: string | null; new_status: string; changed_by_name: string | null; reason: string | null; changed_at: string }>>(
        `/beds/${selectedBed!.id}/history`
      ),
    enabled: Boolean(selectedBed),
  })

  const statusMutation = useMutation({
    mutationFn: ({ bedId, newStatus }: { bedId: number; newStatus: string }) =>
      apiRequest<Bed>(`/beds/${bedId}/status`, {
        method: 'POST',
        body: JSON.stringify({ new_status: newStatus, reason: 'Updated from Bed Management console' }),
      }),
    onSuccess: (updated) => {
      setSelectedBed(updated)
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['bed-history', updated.id] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(`Bed ${updated.bed_code} status changed to ${updated.status}`)
    },
    onError: (err) => {
      showToast(err instanceof ApiError ? err.detail : 'Failed to change bed status', 'error')
    },
  })

  const createBedMutation = useMutation({
    mutationFn: (payload: { bed_code: string; department_id: number; ward_id: number; room_id: number; bed_category: string }) =>
      apiRequest<Bed>('/beds', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: (created) => {
      setAddOpen(false)
      setNewBedCode('')
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      showToast(`Created bed ${created.bed_code}`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to create bed', 'error'),
  })

  const reportMaintMutation = useMutation({
    mutationFn: (payload: { bed_id: number; issue_type: string; description: string; severity: string }) =>
      apiRequest('/maintenance', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      setMaintOpen(false)
      setMaintIssue('')
      setMaintDesc('')
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      setSelectedBed(null)
      showToast('Maintenance ticket recorded and bed placed on hold.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to report maintenance', 'error'),
  })

  const beds = data?.items ?? []

  return (
    <div className="space-y-5">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-1 flex-wrap items-center gap-2.5">
            <div className="relative min-w-52 flex-1 sm:max-w-xs">
              <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-[#94A3B8]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search bed code (e.g. CARD-A)..."
                className="w-full rounded-full bg-[#F7F8FC] py-2 pl-9 pr-4 text-sm text-[#0F172A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/20"
              />
            </div>

            <select
              value={deptFilter}
              onChange={(e) => setDeptFilter(e.target.value)}
              className="rounded-full bg-[#F7F8FC] px-3.5 py-2 text-xs font-semibold text-[#0F172A] focus:outline-none"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={String(d.id)}>
                  {d.name}
                </option>
              ))}
            </select>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-full bg-[#F7F8FC] px-3.5 py-2 text-xs font-semibold text-[#0F172A] focus:outline-none"
            >
              <option value="">All Statuses</option>
              {BED_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="inline-flex rounded-full bg-[#EFF2F9] p-1">
              <button
                onClick={() => setViewMode('grid')}
                className={`rounded-full px-3 py-1 transition-all ${
                  viewMode === 'grid' ? 'bg-white text-[#4F46E5] shadow-xs' : 'text-[#64748B]'
                }`}
                title="Grid layout"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                onClick={() => setViewMode('table')}
                className={`rounded-full px-3 py-1 transition-all ${
                  viewMode === 'table' ? 'bg-white text-[#4F46E5] shadow-xs' : 'text-[#64748B]'
                }`}
                title="Table layout"
              >
                <List className="h-4 w-4" />
              </button>
            </div>

            {hasPermission('beds:manage') && (
              <Button onClick={() => setAddOpen(true)}>
                <Plus className="h-4 w-4" /> Add Bed
              </Button>
            )}
          </div>
        </div>

        <div className="mt-3.5 flex flex-wrap gap-3 border-t border-[#E2E8F0]/70 pt-3">
          {['Available', 'Occupied', 'Discharge Pending', 'Awaiting Cleaning', 'Under Maintenance', 'Reserved'].map((st) => {
            const s = getBedStatusStyle(st)
            return (
              <span key={st} className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#64748B]">
                <span className={`h-2 w-2 rounded-full ${s.dot}`} />
                {st}
              </span>
            )
          })}
        </div>
      </Card>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {Array.from({ length: 10 }).map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
      ) : error ? (
        <ErrorBanner message="Failed to load bed inventory." onRetry={() => void refetch()} />
      ) : beds.length === 0 ? (
        <EmptyState title="No matching beds" description="Try clearing department or status filters." />
      ) : viewMode === 'grid' ? (
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {beds.map((b, idx) => (
            <BedStatusCard
              key={b.id}
              bed={b}
              delayMs={Math.min(idx * 25, 350)}
              onClick={(bed) => setSelectedBed(bed)}
            />
          ))}
        </div>
      ) : (
        <Card className="overflow-x-auto p-4">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                <th className="py-2.5 pr-3">Bed Code</th>
                <th className="py-2.5 pr-3">Department / Ward</th>
                <th className="py-2.5 pr-3">Category</th>
                <th className="py-2.5 pr-3">Status</th>
                <th className="py-2.5 pr-3">Assigned Patient</th>
                <th className="py-2.5">Predicted Ready</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              {beds.map((b) => {
                const style = getBedStatusStyle(b.status)
                return (
                  <tr
                    key={b.id}
                    onClick={() => setSelectedBed(b)}
                    className="cursor-pointer hover:bg-[#F7F8FC]"
                  >
                    <td className="py-3 pr-3 font-mono font-semibold text-[#0F172A]">{b.bed_code}</td>
                    <td className="py-3 pr-3 text-[#475569]">
                      {b.department_name} - {b.ward_name} (Rm {b.room_number})
                    </td>
                    <td className="py-3 pr-3">{b.bed_category}</td>
                    <td className="py-3 pr-3">
                      <Badge className={style.badge}>{b.status}</Badge>
                    </td>
                    <td className="py-3 pr-3 font-medium">{b.current_patient_name || '-'}</td>
                    <td className="py-3 tabular-nums text-[#0891B2]">
                      {formatDateTime(b.predicted_bed_ready_at)}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </Card>
      )}

      <SlideOverPanel
        open={Boolean(selectedBed)}
        onClose={() => setSelectedBed(null)}
        title={selectedBed ? `Bed ${selectedBed.bed_code}` : ''}
        subtitle={
          selectedBed ? `${selectedBed.department_name} - ${selectedBed.ward_name} - Room ${selectedBed.room_number}` : ''
        }
      >
        {selectedBed && (
          <div className="space-y-4">
            <Card className="grid grid-cols-2 gap-3 p-4 text-xs">
              <div className="rounded-2xl bg-[#F7F8FC] p-3">
                <span className="text-[11px] font-medium text-[#64748B]">Current Status</span>
                <div className="mt-1">
                  <Badge className={getBedStatusStyle(selectedBed.status).badge}>{selectedBed.status}</Badge>
                </div>
              </div>
              <div className="rounded-2xl bg-[#F7F8FC] p-3">
                <span className="text-[11px] font-medium text-[#64748B]">Category</span>
                <div className="mt-1 font-semibold text-[#0F172A]">{selectedBed.bed_category}</div>
              </div>
              <div className="rounded-2xl bg-[#F7F8FC] p-3">
                <span className="text-[11px] font-medium text-[#64748B]">Cleaning Status</span>
                <div className="mt-1 font-semibold text-[#0F172A]">{selectedBed.cleaning_status}</div>
              </div>
              <div className="rounded-2xl bg-[#F7F8FC] p-3">
                <span className="text-[11px] font-medium text-[#64748B]">Maintenance</span>
                <div className="mt-1 font-semibold text-[#0F172A]">{selectedBed.maintenance_status}</div>
              </div>
            </Card>

            {selectedBed.current_patient_name && (
              <Card className="bg-[#EEF2FF] p-4 text-xs ring-1 ring-[#C7D2FE]">
                <div className="font-semibold text-[#3730A3]">
                  Assigned Patient: {selectedBed.current_patient_name}
                </div>
                {selectedBed.predicted_discharge_at && (
                  <div className="mt-1 text-[#334155]">
                    Predicted Discharge: {formatDateTime(selectedBed.predicted_discharge_at)} | Ready Est:{' '}
                    {formatDateTime(selectedBed.predicted_bed_ready_at)}
                  </div>
                )}
              </Card>
            )}

            {hasPermission('beds:status_change') && (
              <Card className="space-y-2.5 p-4">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                  Change Operational Status
                </p>
                <div className="flex flex-wrap gap-2">
                  {['Available', 'Reserved', 'Awaiting Cleaning', 'Under Maintenance']
                    .filter((s) => s !== selectedBed.status)
                    .map((st) => (
                      <Button
                        key={st}
                        size="sm"
                        variant="outline"
                        disabled={statusMutation.isPending}
                        onClick={() => statusMutation.mutate({ bedId: selectedBed.id, newStatus: st })}
                      >
                        Set {st}
                      </Button>
                    ))}
                  <Button size="sm" variant="danger" onClick={() => setMaintOpen(true)}>
                    <Wrench className="h-3.5 w-3.5" /> Report Issue
                  </Button>
                </div>
              </Card>
            )}

            <Card className="p-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                Status Audit History
              </p>
              <div className="mt-2.5 divide-y divide-[#F1F5F9]">
                {bedHistory.map((h) => (
                  <div key={h.id} className="py-2.5 text-xs">
                    <div className="flex items-center justify-between font-medium">
                      <span>
                        {h.previous_status || 'Init'} to <strong className="text-[#4F46E5]">{h.new_status}</strong>
                      </span>
                      <span className="text-[11px] tabular-nums text-[#64748B]">{formatDateTime(h.changed_at)}</span>
                    </div>
                    {h.reason && <p className="mt-0.5 text-[11px] text-[#64748B]">{h.reason}</p>}
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}
      </SlideOverPanel>

      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Add New Hospital Bed">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            createBedMutation.mutate({
              bed_code: newBedCode,
              department_id: Number(newBedDept),
              ward_id: Number(newBedWard),
              room_id: Number(newBedRoom),
              bed_category: newBedCat,
            })
          }}
          className="space-y-4 text-sm"
        >
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Bed Code</label>
            <input
              required
              value={newBedCode}
              onChange={(e) => setNewBedCode(e.target.value)}
              placeholder="e.g. CARD-A-C103-B1"
              className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/20"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Department</label>
              <select
                required
                value={newBedDept}
                onChange={(e) => {
                  setNewBedDept(e.target.value)
                  setNewBedWard('')
                  setNewBedRoom('')
                }}
                className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
              >
                <option value="">Select department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Ward</label>
              <select
                required
                value={newBedWard}
                onChange={(e) => {
                  setNewBedWard(e.target.value)
                  setNewBedRoom('')
                }}
                className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
              >
                <option value="">Select ward</option>
                {wards.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Room</label>
              <select
                required
                value={newBedRoom}
                onChange={(e) => setNewBedRoom(e.target.value)}
                className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
              >
                <option value="">Select room</option>
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    Room {r.room_number}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Category</label>
              <select
                value={newBedCat}
                onChange={(e) => setNewBedCat(e.target.value)}
                className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
              >
                <option value="Standard">Standard</option>
                <option value="Telemetry">Telemetry</option>
                <option value="ICU">ICU</option>
                <option value="Isolation">Isolation</option>
                <option value="Pediatric">Pediatric</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createBedMutation.isPending}>
              {createBedMutation.isPending ? 'Saving...' : 'Create Bed'}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={maintOpen} onClose={() => setMaintOpen(false)} title="Report Bed Maintenance Issue">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (!selectedBed) return
            reportMaintMutation.mutate({
              bed_id: selectedBed.id,
              issue_type: maintIssue,
              description: maintDesc,
              severity: maintSeverity,
            })
          }}
          className="space-y-4 text-sm"
        >
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Issue Type</label>
            <input
              required
              value={maintIssue}
              onChange={(e) => setMaintIssue(e.target.value)}
              placeholder="e.g. Oxygen Valve Leak / Bed Frame Motor"
              className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Severity</label>
            <select
              value={maintSeverity}
              onChange={(e) => setMaintSeverity(e.target.value)}
              className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
            >
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Description</label>
            <textarea
              required
              rows={3}
              value={maintDesc}
              onChange={(e) => setMaintDesc(e.target.value)}
              className="mt-1 w-full rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setMaintOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" disabled={reportMaintMutation.isPending}>
              Submit Hold
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
