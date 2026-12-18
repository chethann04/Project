import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { ArrowRightLeft, ClipboardCheck, Plus, RefreshCw, Search, Stethoscope } from 'lucide-react'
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
import { PredictionCard } from '@/components/ui/PredictionCard'
import { formatDateTime } from '@/utils/formatters'
import type { Bed, Department, Patient } from '@/types'

const patientSchema = z.object({
  full_name: z.string().min(2, 'Synthetic patient label required'),
  age: z.coerce.number().min(0).max(120),
  gender: z.string().min(1),
  department_id: z.coerce.number().min(1, 'Select department'),
  admission_type: z.string().min(1),
  primary_diagnosis: z.string().min(2, 'Primary diagnosis required'),
  diagnosis_category: z.string().min(1),
  treatment_category: z.string().min(1),
  severity_score: z.coerce.number().min(1).max(5),
  bed_id: z.string().optional(),
})

type PatientFormValues = z.infer<typeof patientSchema>

export function PatientsPage() {
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [search, setSearch] = useState('')
  const [deptFilter, setDeptFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null)
  const [registerOpen, setRegisterOpen] = useState(false)
  const [transferOpen, setTransferOpen] = useState(false)
  const [targetBedId, setTargetBedId] = useState('')

  const [stability, setStability] = useState(7)
  const [mobility, setMobility] = useState('Assisted')
  const [oxygenDep, setOxygenDep] = useState(false)
  const [vitalsOk, setVitalsOk] = useState(true)
  const [progressNote, setProgressNote] = useState('')
  const [readinessScore, setReadinessScore] = useState(8)
  const [readinessStatus, setReadinessStatus] = useState('Ready for Discharge')

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const { data: availableBeds = [] } = useQuery({
    queryKey: ['available-beds'],
    queryFn: () => apiRequest<Bed[]>('/beds/availability'),
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['patients', search, deptFilter, statusFilter, page],
    queryFn: () => {
      const p = new URLSearchParams({ page: String(page), page_size: '15' })
      if (search) p.set('search', search)
      if (deptFilter) p.set('department_id', deptFilter)
      if (statusFilter) p.set('status', statusFilter)
      return apiRequest<{ items: Patient[]; total: number; page: number; page_size: number }>(`/patients?${p.toString()}`)
    },
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PatientFormValues>({
    resolver: zodResolver(patientSchema),
    defaultValues: {
      full_name: `Synthetic Patient ${Math.floor(2000 + Math.random() * 800)}`,
      age: 54,
      gender: 'Female',
      admission_type: 'Urgent',
      diagnosis_category: 'Cardiovascular',
      treatment_category: 'Medical',
      severity_score: 2,
    },
  })

  const registerMutation = useMutation({
    mutationFn: (vals: PatientFormValues) =>
      apiRequest<Patient>('/patients', {
        method: 'POST',
        body: JSON.stringify({
          ...vals,
          bed_id: vals.bed_id ? Number(vals.bed_id) : null,
          admit_immediately: true,
        }),
      }),
    onSuccess: (created) => {
      setRegisterOpen(false)
      reset()
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['available-beds'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(`Registered ${created.full_name} (${created.mrn}) and generated AI turnover estimate.`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Registration failed', 'error'),
  })

  const progressMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/patients/${selectedPatient!.id}/progress`, {
        method: 'POST',
        body: JSON.stringify({
          clinical_stability_score: Number(stability),
          mobility_status: mobility,
          oxygen_dependency: oxygenDep,
          vitals_stable: vitalsOk,
          progress_note: progressNote || 'Clinical rounding progress recorded',
          patient_status: stability >= 8 ? 'Recovering' : 'Under Treatment',
        }),
      }),
    onSuccess: async () => {
      setProgressNote('')
      const updated = await apiRequest<Patient>(`/patients/${selectedPatient!.id}`)
      setSelectedPatient(updated)
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast('Clinical progress saved and AI discharge prediction recalculated.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to record progress', 'error'),
  })

  const assessmentMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/patients/${selectedPatient!.id}/assessments`, {
        method: 'POST',
        body: JSON.stringify({
          readiness_status: readinessStatus,
          readiness_score: Number(readinessScore),
          medication_reconciled: true,
          follow_up_arranged: true,
        }),
      }),
    onSuccess: async () => {
      const updated = await apiRequest<Patient>(`/patients/${selectedPatient!.id}`)
      setSelectedPatient(updated)
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast('Discharge readiness recorded and prediction updated.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to save assessment', 'error'),
  })

  const initiateDischargeMutation = useMutation({
    mutationFn: (approveNow: boolean) =>
      apiRequest('/discharges', {
        method: 'POST',
        body: JSON.stringify({
          admission_id: selectedPatient!.active_admission_id,
          discharge_summary: 'Clinical discharge workflow initiated',
          approve_immediately: approveNow,
        }),
      }),
    onSuccess: async (_, approveNow) => {
      const updated = await apiRequest<Patient>(`/patients/${selectedPatient!.id}`)
      setSelectedPatient(updated)
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['discharges'] })
      queryClient.invalidateQueries({ queryKey: ['housekeeping'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
      showToast(approveNow ? 'Discharge approved! Bed moved to Awaiting Cleaning queue.' : 'Discharge submitted for physician approval.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Discharge action failed', 'error'),
  })

  const transferMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/admissions/${selectedPatient!.active_admission_id}/transfer-bed`, {
        method: 'POST',
        body: JSON.stringify({ target_bed_id: Number(targetBedId), reason: 'Clinical ward transfer' }),
      }),
    onSuccess: async () => {
      setTransferOpen(false)
      setTargetBedId('')
      const updated = await apiRequest<Patient>(`/patients/${selectedPatient!.id}`)
      setSelectedPatient(updated)
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      queryClient.invalidateQueries({ queryKey: ['beds'] })
      queryClient.invalidateQueries({ queryKey: ['available-beds'] })
      showToast('Patient transferred; prior bed queued for housekeeping.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Transfer failed', 'error'),
  })

  const patients = data?.items ?? []
  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / 15))

  return (
    <div className="space-y-5">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-1 flex-wrap items-center gap-2.5">
            <div className="relative min-w-56 flex-1 sm:max-w-xs">
              <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-[#9CA3AF]" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  setPage(1)
                }}
                placeholder="Search synthetic name, MRN, diagnosis..."
                className="w-full rounded-full bg-[#F5F6F8] py-2 pl-9 pr-4 text-sm text-[#111827] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#1D3557]/20"
              />
            </div>

            <select
              value={deptFilter}
              onChange={(e) => {
                setDeptFilter(e.target.value)
                setPage(1)
              }}
              className="rounded-full bg-[#F5F6F8] px-3.5 py-2 text-xs font-semibold text-[#111827] focus:outline-none"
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
              onChange={(e) => {
                setStatusFilter(e.target.value)
                setPage(1)
              }}
              className="rounded-full bg-[#F5F6F8] px-3.5 py-2 text-xs font-semibold text-[#111827] focus:outline-none"
            >
              <option value="">All Statuses</option>
              {['Admitted', 'Under Treatment', 'Recovering', 'Discharge Assessment', 'Discharged'].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          {hasPermission('patients:manage') && (
            <Button onClick={() => setRegisterOpen(true)}>
              <Plus className="h-4 w-4" /> Register Patient
            </Button>
          )}
        </div>
      </Card>

      {isLoading ? (
        <Skeleton className="h-96" />
      ) : error ? (
        <ErrorBanner message="Failed to load patient records." onRetry={() => void refetch()} />
      ) : patients.length === 0 ? (
        <EmptyState title="No patients found" description="Adjust filters or register a new synthetic patient." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.06] bg-[#FAFAFB] text-[#6B7280]">
                  <th className="px-5 py-3.5 font-semibold">Patient / MRN</th>
                  <th className="px-4 py-3.5 font-semibold">Department</th>
                  <th className="px-4 py-3.5 font-semibold">Bed</th>
                  <th className="px-4 py-3.5 font-semibold">Diagnosis</th>
                  <th className="px-4 py-3.5 font-semibold">Status</th>
                  <th className="px-4 py-3.5 font-semibold">AI Discharge Est.</th>
                  <th className="px-5 py-3.5 font-semibold">Bed Ready Est.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {patients.map((p) => (
                  <tr
                    key={p.id}
                    onClick={() => setSelectedPatient(p)}
                    className="cursor-pointer transition-colors hover:bg-[#EFF4FA]/60"
                  >
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-[#111827]">{p.full_name}</div>
                      <div className="text-[11px] text-[#6B7280]">
                        {p.mrn} - {p.age}y {p.gender}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-medium text-[#111827]">{p.department_name || '-'}</div>
                      <div className="text-[11px] text-[#6B7280]">{p.admission_type}</div>
                    </td>
                    <td className="px-4 py-3.5 font-mono font-semibold text-[#1D3557]">
                      {p.assigned_bed_code || 'Unassigned'}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="max-w-44 truncate text-[#374151]">{p.primary_diagnosis}</div>
                      <div className="text-[11px] text-[#6B7280]">{p.treatment_category}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <Badge className="border-black/[0.06] bg-[#F5F6F8] text-[#374151]">
                        {p.current_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 tabular-nums">
                      {p.latest_prediction ? formatDateTime(p.latest_prediction.predicted_discharge_at) : '-'}
                    </td>
                    <td className="px-5 py-3.5 font-semibold tabular-nums text-[#2A6F68]">
                      {p.latest_prediction ? formatDateTime(p.latest_prediction.predicted_bed_ready_at) : '-'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-black/[0.06] px-5 py-3.5 text-xs">
            <span className="text-[#6B7280]">
              Page {page} of {totalPages} ({data?.total || 0} patients)
            </span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((x) => x - 1)}>
                Previous
              </Button>
              <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage((x) => x + 1)}>
                Next
              </Button>
            </div>
          </div>
        </Card>
      )}

      <SlideOverPanel
        open={Boolean(selectedPatient)}
        onClose={() => setSelectedPatient(null)}
        title={selectedPatient ? selectedPatient.full_name : ''}
        subtitle={
          selectedPatient
            ? `${selectedPatient.mrn} - ${selectedPatient.department_name || ''} - Bed ${selectedPatient.assigned_bed_code || 'Unassigned'}`
            : ''
        }
      >
        {selectedPatient && (
          <div className="space-y-4">
            {selectedPatient.latest_prediction && (
              <PredictionCard
                patientName={selectedPatient.full_name}
                predictedDischargeAt={selectedPatient.latest_prediction.predicted_discharge_at}
                predictedCleaningMinutes={selectedPatient.latest_prediction.predicted_cleaning_minutes}
                predictedBedReadyAt={selectedPatient.latest_prediction.predicted_bed_ready_at}
                confidenceLowerAt={selectedPatient.latest_prediction.confidence_lower_at}
                confidenceUpperAt={selectedPatient.latest_prediction.confidence_upper_at}
                confidenceScore={selectedPatient.latest_prediction.confidence_score}
                modelVersion={selectedPatient.latest_prediction.discharge_model_version}
                isDemonstration={selectedPatient.latest_prediction.is_demonstration}
                contributingFactors={selectedPatient.latest_prediction.contributing_factors}
              />
            )}

            {selectedPatient.active_admission_id && (
              <div className="flex flex-wrap gap-2">
                {hasPermission('beds:assign') && (
                  <Button size="sm" variant="outline" onClick={() => setTransferOpen(true)}>
                    <ArrowRightLeft className="h-3.5 w-3.5" /> Transfer Bed
                  </Button>
                )}
                {hasPermission('discharge:assess') && (
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={initiateDischargeMutation.isPending}
                    onClick={() => initiateDischargeMutation.mutate(false)}
                  >
                    <ClipboardCheck className="h-3.5 w-3.5" /> Initiate Discharge
                  </Button>
                )}
                {hasPermission('discharge:approve') && (
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={initiateDischargeMutation.isPending}
                    onClick={() => initiateDischargeMutation.mutate(true)}
                  >
                    Approve & Discharge Now
                  </Button>
                )}
              </div>
            )}

            {selectedPatient.active_admission_id && hasPermission('patients:progress') && (
              <Card className="p-4">
                <div className="flex items-center gap-2 text-sm font-semibold text-[#111827]">
                  <Stethoscope className="h-4 w-4 text-[#1D3557]" />
                  Update Clinical Progress
                </div>
                <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="font-medium text-[#6B7280]">Stability Score (1-10)</label>
                    <input
                      type="number"
                      min={1}
                      max={10}
                      value={stability}
                      onChange={(e) => setStability(Number(e.target.value))}
                      className="mt-1 w-full rounded-xl bg-[#F5F6F8] px-3 py-2"
                    />
                  </div>
                  <div>
                    <label className="font-medium text-[#6B7280]">Mobility</label>
                    <select
                      value={mobility}
                      onChange={(e) => setMobility(e.target.value)}
                      className="mt-1 w-full rounded-xl bg-[#F5F6F8] px-3 py-2"
                    >
                      <option value="Independent">Independent</option>
                      <option value="Assisted">Assisted</option>
                      <option value="Bedbound">Bedbound</option>
                    </select>
                  </div>
                  <label className="flex items-center gap-2 font-medium text-[#374151]">
                    <input type="checkbox" checked={oxygenDep} onChange={(e) => setOxygenDep(e.target.checked)} />
                    Oxygen dependency
                  </label>
                  <label className="flex items-center gap-2 font-medium text-[#374151]">
                    <input type="checkbox" checked={vitalsOk} onChange={(e) => setVitalsOk(e.target.checked)} />
                    Vitals stable
                  </label>
                </div>
                <textarea
                  rows={2}
                  value={progressNote}
                  onChange={(e) => setProgressNote(e.target.value)}
                  placeholder="Clinical rounding note..."
                  className="mt-3 w-full rounded-xl bg-[#F5F6F8] px-3 py-2 text-xs"
                />
                <Button
                  size="sm"
                  className="mt-3"
                  disabled={progressMutation.isPending}
                  onClick={() => progressMutation.mutate()}
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Save Progress & Update Prediction
                </Button>
              </Card>
            )}

            {selectedPatient.active_admission_id && hasPermission('discharge:assess') && (
              <Card className="p-4">
                <p className="text-sm font-semibold text-[#111827]">Discharge Readiness Assessment</p>
                <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="font-medium text-[#6B7280]">Readiness Status</label>
                    <select
                      value={readinessStatus}
                      onChange={(e) => setReadinessStatus(e.target.value)}
                      className="mt-1 w-full rounded-xl bg-[#F5F6F8] px-3 py-2"
                    >
                      <option value="Not Ready">Not Ready</option>
                      <option value="In Review">In Review</option>
                      <option value="Ready for Discharge">Ready for Discharge</option>
                    </select>
                  </div>
                  <div>
                    <label className="font-medium text-[#6B7280]">Readiness Score (1-10)</label>
                    <input
                      type="number"
                      min={1}
                      max={10}
                      value={readinessScore}
                      onChange={(e) => setReadinessScore(Number(e.target.value))}
                      className="mt-1 w-full rounded-xl bg-[#F5F6F8] px-3 py-2"
                    />
                  </div>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  className="mt-3"
                  disabled={assessmentMutation.isPending}
                  onClick={() => assessmentMutation.mutate()}
                >
                  Record Readiness Assessment
                </Button>
              </Card>
            )}
          </div>
        )}
      </SlideOverPanel>

      <Modal open={registerOpen} onClose={() => setRegisterOpen(false)} title="Register Synthetic Patient & Admit">
        <form onSubmit={handleSubmit((vals) => registerMutation.mutate(vals))} className="space-y-3.5 text-sm">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Synthetic Patient Label</label>
            <input
              {...register('full_name')}
              className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
            />
            {errors.full_name && <p className="mt-1 text-xs text-[#B42318]">{errors.full_name.message}</p>}
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Age</label>
              <input type="number" {...register('age')} className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5" />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Gender</label>
              <select {...register('gender')} className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5">
                <option value="Female">Female</option>
                <option value="Male">Male</option>
                <option value="Other">Other</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Severity (1-5)</label>
              <input
                type="number"
                min={1}
                max={5}
                {...register('severity_score')}
                className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Department</label>
              <select {...register('department_id')} className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5">
                <option value="">Select department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Admission Type</label>
              <select {...register('admission_type')} className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5">
                <option value="Emergency">Emergency</option>
                <option value="Urgent">Urgent</option>
                <option value="Elective">Elective</option>
                <option value="Transfer">Transfer</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Primary Diagnosis</label>
            <input
              {...register('primary_diagnosis')}
              placeholder="e.g. Post-operative cardiac observation"
              className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Treatment Category</label>
              <select {...register('treatment_category')} className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5">
                <option value="Medical">Medical</option>
                <option value="Surgical">Surgical</option>
                <option value="Observation">Observation</option>
                <option value="Intensive Care">Intensive Care</option>
                <option value="Rehabilitation">Rehabilitation</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">Assign Available Bed</label>
              <select {...register('bed_id')} className="mt-1 w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5">
                <option value="">No bed assigned yet</option>
                {availableBeds.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.bed_code} ({b.department_name} - {b.bed_category})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setRegisterOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting || registerMutation.isPending}>
              Register & Predict Turnover
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={transferOpen} onClose={() => setTransferOpen(false)} title="Transfer Patient to Another Bed">
        <div className="space-y-4 text-sm">
          <p className="text-xs text-[#6B7280]">
            Select an available target bed. The patient&apos;s current bed will automatically move to Awaiting Cleaning.
          </p>
          <select
            value={targetBedId}
            onChange={(e) => setTargetBedId(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F6F8] px-3.5 py-2.5"
          >
            <option value="">Select available bed...</option>
            {availableBeds.map((b) => (
              <option key={b.id} value={b.id}>
                {b.bed_code} - {b.department_name} ({b.bed_category})
              </option>
            ))}
          </select>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setTransferOpen(false)}>
              Cancel
            </Button>
            <Button
              disabled={!targetBedId || transferMutation.isPending}
              onClick={() => transferMutation.mutate()}
            >
              Confirm Transfer
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
