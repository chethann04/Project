import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BedDouble, Clock, Plus } from 'lucide-react'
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
} from '@/components/ui/Primitives'
import { formatDateTime, getPriorityBadge } from '@/utils/formatters'
import type { AdmissionRequest, Bed, Department } from '@/types'

export function AdmissionsPage() {
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [statusFilter, setStatusFilter] = useState('Waiting')
  const [createOpen, setCreateOpen] = useState(false)
  const [assignReq, setAssignReq] = useState<AdmissionRequest | null>(null)
  const [selectedBedId, setSelectedBedId] = useState('')

  const [patientName, setPatientName] = useState('')
  const [age, setAge] = useState(52)
  const [gender, setGender] = useState('Female')
  const [diagnosis, setDiagnosis] = useState('')
  const [deptId, setDeptId] = useState('')
  const [bedCategory, setBedCategory] = useState('Standard')
  const [priority, setPriority] = useState('Standard')
  const [notes, setNotes] = useState('')

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const { data: availableBeds = [] } = useQuery({
    queryKey: ['available-beds', assignReq?.department_id],
    queryFn: () => apiRequest<Bed[]>('/beds/availability'),
    enabled: Boolean(assignReq),
  })

  const { data: requests = [], isLoading, error, refetch } = useQuery({
    queryKey: ['admission-requests', statusFilter],
    queryFn: () =>
      apiRequest<AdmissionRequest[]>(`/admissions/requests${statusFilter ? `?status=${statusFilter}` : ''}`),
  })

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<AdmissionRequest>('/admissions/requests', {
        method: 'POST',
        body: JSON.stringify({
          patient_name: patientName,
          age: Number(age),
          gender,
          primary_diagnosis: diagnosis,
          department_id: Number(deptId),
          preferred_bed_category: bedCategory,
          priority,
          notes,
        }),
      }),
    onSuccess: (created) => {
      setCreateOpen(false)
      setPatientName('')
      setDiagnosis('')
      setNotes('')
      queryClient.invalidateQueries({ queryKey: ['admission-requests'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(`Registered admission request for ${created.patient_name}`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to create request', 'error'),
  })

  const assignMutation = useMutation({
    mutationFn: () =>
      apiRequest<AdmissionRequest>(`/admissions/requests/${assignReq!.id}/assign-bed`, {
        method: 'POST',
        body: JSON.stringify({ bed_id: Number(selectedBedId) }),
      }),
    onSuccess: (fulfilled) => {
      setAssignReq(null)
      setSelectedBedId('')
      queryClient.invalidateQueries({ queryKey: ['admission-requests'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(`Assigned ${fulfilled.assigned_bed_code} to ${fulfilled.patient_name}`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Assignment failed', 'error'),
  })

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div>
          <h2 className="text-sm font-semibold text-[#111827]">Admission Requests & Waiting List</h2>
          <p className="text-xs text-[#6B7280]">
            Clinical priority is recorded strictly as assigned by authorized clinical staff. Wait times align with predicted bed availability.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-full bg-[#F5F6F8] px-3.5 py-2 text-xs font-semibold text-[#111827]"
          >
            <option value="">All Requests</option>
            <option value="Waiting">Waiting</option>
            <option value="Bed Assigned">Bed Assigned</option>
            <option value="Cancelled">Cancelled</option>
          </select>
          {hasPermission('admissions:manage') && (
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" /> New Admission Request
            </Button>
          )}
        </div>
      </Card>

      {isLoading ? (
        <Skeleton className="h-72" />
      ) : error ? (
        <ErrorBanner message="Failed to load waiting list." onRetry={() => void refetch()} />
      ) : requests.length === 0 ? (
        <EmptyState title="No admission requests" description="Waiting list is clear for this filter." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.06] bg-[#FAFAFB] text-[#6B7280]">
                  <th className="px-5 py-3.5 font-semibold">Patient</th>
                  <th className="px-4 py-3.5 font-semibold">Department & Category</th>
                  <th className="px-4 py-3.5 font-semibold">Clinical Priority</th>
                  <th className="px-4 py-3.5 font-semibold">Est. Wait & Next Ready Bed</th>
                  <th className="px-4 py-3.5 font-semibold">Status</th>
                  <th className="px-5 py-3.5 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {requests.map((r) => (
                  <tr key={r.id}>
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-[#111827]">{r.patient_name}</div>
                      <div className="text-[11px] text-[#6B7280]">{r.mrn}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-medium text-[#111827]">{r.department_name}</div>
                      <div className="text-[11px] text-[#6B7280]">Prefers {r.preferred_bed_category}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <Badge className={getPriorityBadge(r.priority)}>{r.priority}</Badge>
                    </td>
                    <td className="px-4 py-3.5">
                      {r.status === 'Waiting' ? (
                        <div>
                          <div className="flex items-center gap-1 font-medium tabular-nums text-[#111827]">
                            <Clock className="h-3.5 w-3.5 text-[#1D3557]" /> ~{r.estimated_wait_minutes ?? '-'} mins
                          </div>
                          {r.next_predicted_bed_code && (
                            <div className="text-[11px] text-[#2A6F68]">
                              Next est: {r.next_predicted_bed_code} ({formatDateTime(r.next_predicted_ready_at)})
                            </div>
                          )}
                        </div>
                      ) : (
                        <span className="font-mono font-semibold text-[#1E6B47]">
                          {r.assigned_bed_code || 'Closed'}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <Badge className="border-black/[0.06] bg-[#F5F6F8] text-[#374151]">{r.status}</Badge>
                    </td>
                    <td className="px-5 py-3.5">
                      {r.status === 'Waiting' && hasPermission('beds:assign') && (
                        <Button size="sm" onClick={() => setAssignReq(r)}>
                          <BedDouble className="h-3.5 w-3.5" /> Assign Bed
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Register Admission Request">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            createMutation.mutate()
          }}
          className="space-y-3.5 text-sm"
        >
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Synthetic Patient Name</label>
            <input
              required
              value={patientName}
              onChange={(e) => setPatientName(e.target.value)}
              placeholder="e.g. Synthetic Patient 3012"
              className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Age</label>
              <input
                type="number"
                required
                value={age}
                onChange={(e) => setAge(Number(e.target.value))}
                className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Gender</label>
              <select
                value={gender}
                onChange={(e) => setGender(e.target.value)}
                className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
              >
                <option value="Female">Female</option>
                <option value="Male">Male</option>
                <option value="Other">Other</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Primary Diagnosis</label>
            <input
              required
              value={diagnosis}
              onChange={(e) => setDiagnosis(e.target.value)}
              className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
            />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Department</label>
              <select
                required
                value={deptId}
                onChange={(e) => setDeptId(e.target.value)}
                className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-2.5 py-2.5"
              >
                <option value="">Select</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Bed Category</label>
              <select
                value={bedCategory}
                onChange={(e) => setBedCategory(e.target.value)}
                className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-2.5 py-2.5"
              >
                <option value="Standard">Standard</option>
                <option value="Telemetry">Telemetry</option>
                <option value="ICU">ICU</option>
                <option value="Isolation">Isolation</option>
                <option value="Pediatric">Pediatric</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Clinician Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-2.5 py-2.5"
              >
                <option value="Emergency">Emergency</option>
                <option value="Urgent">Urgent</option>
                <option value="Standard">Standard</option>
                <option value="Elective">Elective</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Notes</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMutation.isPending}>
              Add to Queue
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(assignReq)} onClose={() => setAssignReq(null)} title="Assign Bed to Waiting Patient">
        {assignReq && (
          <div className="space-y-4 text-sm">
            <div className="rounded-2xl bg-[#F5F6F8] p-3.5 text-xs">
              <strong>{assignReq.patient_name}</strong> - Requests {assignReq.department_name} ({assignReq.preferred_bed_category})
            </div>
            <select
              value={selectedBedId}
              onChange={(e) => setSelectedBedId(e.target.value)}
              className="w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
            >
              <option value="">Select available/ready bed...</option>
              {availableBeds.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.bed_code} - {b.department_name} - {b.bed_category} ({b.status})
                </option>
              ))}
            </select>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setAssignReq(null)}>
                Cancel
              </Button>
              <Button disabled={!selectedBedId || assignMutation.isPending} onClick={() => assignMutation.mutate()}>
                Confirm Bed Assignment
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
