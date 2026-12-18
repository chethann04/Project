import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BrainCircuit,
  Cpu,
  RefreshCw,
  ShieldAlert,
  Upload,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest, ApiError } from '@/services/api'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/components/ui/Toast'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Skeleton,
} from '@/components/ui/Primitives'
import { PredictionCard } from '@/components/ui/PredictionCard'
import { formatDateTime } from '@/utils/formatters'
import type { Department, PredictionRecord, Ward } from '@/types'

interface ForecastData {
  generated_at: string
  total_beds: number
  currently_available: number
  currently_occupied: number
  currently_cleaning: number
  currently_maintenance: number
  waiting_list_count: number
  windows: Array<{
    window: string
    hours: number
    expected_available_beds: number
    expected_occupied_beds: number
    expected_discharges: number
    expected_cleaning_completions: number
    expected_new_admissions: number
    predicted_occupancy_pct: number
  }>
  department_demand: Array<{
    department_id: number
    department_name: string
    total_beds: number
    occupied_beds: number
    available_beds: number
    cleaning_beds: number
    maintenance_beds: number
    waiting_requests: number
    expected_ready_24h: number
    occupancy_pct: number
    shortage_risk: string
  }>
}

interface ModelVersion {
  id: number
  version_tag: string
  model_type: string
  algorithm: string
  training_records_count: number
  mae_hours: number | null
  rmse_hours: number | null
  r2_score: number | null
  is_synthetic_trained: boolean
  is_active: boolean
  trained_at: string
  metrics_json?: {
    comparison?: Array<{
      algorithm: string
      mae: number
      rmse: number
      r2: number
      validation_samples: number
    }>
    feature_importance?: Record<string, number>
  }
}

export function PredictionsPage() {
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [tab, setTab] = useState<'forecast' | 'patients' | 'models'>('forecast')
  const [deptId, setDeptId] = useState('')
  const [wardId, setWardId] = useState('')
  const [bedCat, setBedCat] = useState('')
  const [selectedPred, setSelectedPred] = useState<PredictionRecord | null>(null)
  const [uploadType, setUploadType] = useState<'admissions' | 'cleaning'>('admissions')

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const { data: wards = [] } = useQuery({
    queryKey: ['wards', deptId],
    queryFn: () => apiRequest<Ward[]>(`/wards${deptId ? `?department_id=${deptId}` : ''}`),
  })

  const { data: forecast, isLoading: loadingForecast, error: forecastError, refetch } = useQuery({
    queryKey: ['forecast', deptId, wardId, bedCat],
    queryFn: () => {
      const p = new URLSearchParams()
      if (deptId) p.set('department_id', deptId)
      if (wardId) p.set('ward_id', wardId)
      if (bedCat) p.set('bed_category', bedCat)
      const q = p.toString()
      return apiRequest<ForecastData>(`/predictions/forecast${q ? `?${q}` : ''}`)
    },
  })

  const { data: predictions = [], isLoading: loadingPreds } = useQuery({
    queryKey: ['predictions-list', deptId],
    queryFn: () =>
      apiRequest<PredictionRecord[]>(
        `/predictions?active_only=true${deptId ? `&department_id=${deptId}` : ''}`
      ),
  })

  const { data: models = [] } = useQuery({
    queryKey: ['ml-models'],
    queryFn: () => apiRequest<ModelVersion[]>('/predictions/models'),
  })

  const recalcMutation = useMutation({
    mutationFn: (admissionId: number) =>
      apiRequest<PredictionRecord>('/predictions/predict', {
        method: 'POST',
        body: JSON.stringify({ admission_id: admissionId, operational_delay_minutes: 0 }),
      }),
    onSuccess: (updated) => {
      setSelectedPred(updated)
      queryClient.invalidateQueries({ queryKey: ['predictions-list'] })
      queryClient.invalidateQueries({ queryKey: ['forecast'] })
      showToast(`Updated turnover estimate for ${updated.patient_name}`)
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Prediction failed', 'error'),
  })

  const retrainMutation = useMutation({
    mutationFn: () => apiRequest('/predictions/retrain?n_synthetic_records=1200', { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ml-models'] })
      queryClient.invalidateQueries({ queryKey: ['predictions-list'] })
      showToast('ML models retrained, evaluated with time-based split, and activated!')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Retraining failed', 'error'),
  })

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    try {
      const res = await apiRequest<{ message: string }>(`/predictions/upload-dataset?dataset_type=${uploadType}`, {
        method: 'POST',
        body: form,
      })
      showToast(res.message)
    } catch (err) {
      showToast(err instanceof ApiError ? err.detail : 'Upload failed', 'error')
    }
  }

  const activeDischargeModel = models.find((m) => m.is_active && m.model_type === 'discharge_duration')

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap rounded-full bg-[#E4E4E7]/80 p-1">
          {[
            { id: 'forecast', label: 'Availability Forecast (6h-7d)' },
            { id: 'patients', label: 'Patient Turnover' },
            { id: 'models', label: 'ML Models & Governance' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as typeof tab)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
                tab === t.id
                  ? 'bg-white text-[#111111] shadow-xs'
                  : 'text-[#71717A] hover:text-[#111111]'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={deptId}
            onChange={(e) => {
              setDeptId(e.target.value)
              setWardId('')
            }}
            className="rounded-full border border-black/[0.08] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#111111] shadow-xs"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          {tab === 'forecast' && (
            <>
              <select
                value={wardId}
                onChange={(e) => setWardId(e.target.value)}
                className="rounded-full border border-black/[0.08] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#111111] shadow-xs"
              >
                <option value="">All Wards</option>
                {wards.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
              <select
                value={bedCat}
                onChange={(e) => setBedCat(e.target.value)}
                className="rounded-full border border-black/[0.08] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#111111] shadow-xs"
              >
                <option value="">All Categories</option>
                {['Standard', 'Telemetry', 'ICU', 'Isolation', 'Pediatric'].map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2.5 rounded-[20px] border border-black/[0.08] bg-white px-4 py-3 text-xs text-[#3F3F46]">
        <ShieldAlert className="h-4 w-4 shrink-0 text-[#111111]" />
        <span>
          <strong>Clinical Authority Notice:</strong> Predictions are operational capacity estimates calibrated on synthetic demonstration data. They never trigger automatic patient discharges or override clinical triage.
        </span>
      </div>

      {tab === 'forecast' && (
        <>
          {loadingForecast ? (
            <Skeleton className="h-80" />
          ) : forecastError || !forecast ? (
            <ErrorBanner message="Unable to compute availability forecast." onRetry={() => void refetch()} />
          ) : (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
                {forecast.windows.map((w, idx) => (
                  <Card key={w.window} style={{ animationDelay: `${idx * 55}ms` }} className="p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">
                      {w.window}
                    </div>
                    <div className="mt-2 flex items-baseline justify-between">
                      <div>
                        <div className="text-[28px] font-semibold tabular-nums text-[#111111]">
                          {w.expected_available_beds}
                        </div>
                        <div className="text-[11px] text-[#71717A]">Expected Available</div>
                      </div>
                      <div className="text-right">
                        <div className="text-sm font-semibold tabular-nums">{w.predicted_occupancy_pct}%</div>
                        <div className="text-[11px] text-[#71717A]">Occupancy</div>
                      </div>
                    </div>
                    <div className="mt-3 space-y-1 border-t border-black/[0.05] pt-2.5 text-[11px] text-[#71717A]">
                      <div className="flex justify-between">
                        <span>Expected Discharges:</span>
                        <strong className="text-[#111111]">{w.expected_discharges}</strong>
                      </div>
                      <div className="flex justify-between">
                        <span>Expected Admissions:</span>
                        <strong className="text-[#111111]">{w.expected_new_admissions}</strong>
                      </div>
                    </div>
                  </Card>
                ))}
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card style={{ animationDelay: '180ms' }} className="p-5">
                  <h3 className="text-sm font-semibold tracking-tight">Projected Bed Capacity by Horizon</h3>
                  <div className="mt-4 h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={forecast.windows}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" />
                        <XAxis dataKey="window" tick={{ fontSize: 11, fill: '#71717A' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#71717A' }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Line type="monotone" dataKey="expected_available_beds" name="Available Beds" stroke="#047857" strokeWidth={2.5} />
                        <Line type="monotone" dataKey="expected_occupied_beds" name="Occupied Beds" stroke="#D97706" strokeWidth={2.5} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </Card>

                <Card style={{ animationDelay: '240ms' }} className="p-5">
                  <h3 className="text-sm font-semibold tracking-tight">Expected Discharges vs New Admissions</h3>
                  <div className="mt-4 h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={forecast.windows}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" />
                        <XAxis dataKey="window" tick={{ fontSize: 11, fill: '#71717A' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#71717A' }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar dataKey="expected_discharges" name="Expected Discharges" fill="#047857" radius={[6, 6, 0, 0]} />
                        <Bar dataKey="expected_new_admissions" name="Expected Admissions" fill="#D97706" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
              </div>

              <Card style={{ animationDelay: '280ms' }} className="overflow-x-auto p-5">
                <h3 className="text-sm font-semibold tracking-tight">Department-Wise Demand & Bottleneck Risk (24h Outlook)</h3>
                <table className="mt-3 w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-black/[0.06] text-[#71717A]">
                      <th className="py-2 pr-3">Department</th>
                      <th className="py-2 pr-3">Total / Occ / Open</th>
                      <th className="py-2 pr-3">Cleaning / Maint</th>
                      <th className="py-2 pr-3">Waiting List</th>
                      <th className="py-2 pr-3">Ready in 24h</th>
                      <th className="py-2">Shortage Risk</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-black/[0.05]">
                    {forecast.department_demand.map((d) => (
                      <tr key={d.department_id}>
                        <td className="py-3 pr-3 font-semibold text-[#111111]">{d.department_name}</td>
                        <td className="py-3 pr-3 tabular-nums">
                          {d.total_beds} / {d.occupied_beds} / <span className="font-semibold text-[#14532D]">{d.available_beds}</span> ({d.occupancy_pct}%)
                        </td>
                        <td className="py-3 pr-3">
                          {d.cleaning_beds} clean / {d.maintenance_beds} maint
                        </td>
                        <td className="py-3 pr-3 tabular-nums">{d.waiting_requests}</td>
                        <td className="py-3 pr-3 font-semibold tabular-nums text-[#111111]">+{d.expected_ready_24h}</td>
                        <td className="py-3">
                          <Badge
                            className={
                              d.shortage_risk === 'High'
                                ? 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]'
                                : d.shortage_risk === 'Moderate'
                                  ? 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]'
                                  : 'border-[#BBF7D0] bg-[#F0FDF4] text-[#15803D]'
                            }
                          >
                            {d.shortage_risk}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </div>
          )}
        </>
      )}

      {tab === 'patients' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="overflow-x-auto p-5 lg:col-span-2">
            <h3 className="mb-3 text-sm font-semibold tracking-tight">Active Patient Bed Turnover Predictions</h3>
            {loadingPreds ? (
              <Skeleton className="h-64" />
            ) : predictions.length === 0 ? (
              <EmptyState title="No active predictions" description="Admit patients to generate turnover predictions." />
            ) : (
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-black/[0.06] text-[#71717A]">
                    <th className="py-2 pr-3">Patient</th>
                    <th className="py-2 pr-3">Bed / Dept</th>
                    <th className="py-2 pr-3">Discharge Est.</th>
                    <th className="py-2 pr-3">Clean</th>
                    <th className="py-2 pr-3">Bed Ready</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-black/[0.05]">
                  {predictions.map((p) => (
                    <tr
                      key={p.id}
                      onClick={() => setSelectedPred(p)}
                      className={`cursor-pointer transition-colors hover:bg-[#F5F5F7] ${
                        selectedPred?.id === p.id ? 'bg-[#F5F5F7]' : ''
                      }`}
                    >
                      <td className="py-3 pr-3">
                        <div className="font-semibold text-[#111111]">{p.patient_name}</div>
                        <div className="text-[11px] text-[#71717A]">{p.mrn}</div>
                      </td>
                      <td className="py-3 pr-3">
                        <span className="font-mono font-semibold text-[#111111]">{p.bed_code || '-'}</span>
                        <div className="text-[11px] text-[#71717A]">{p.department_name}</div>
                      </td>
                      <td className="py-3 pr-3 tabular-nums">{formatDateTime(p.predicted_discharge_at)}</td>
                      <td className="py-3 pr-3 font-medium text-[#52525B]">{p.predicted_cleaning_minutes}m</td>
                      <td className="py-3 pr-3 font-semibold tabular-nums text-[#111111]">
                        {formatDateTime(p.predicted_bed_ready_at)}
                      </td>
                      <td className="py-3">
                        {hasPermission('predictions:run') && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={(e) => {
                              e.stopPropagation()
                              recalcMutation.mutate(p.admission_id)
                            }}
                          >
                            <RefreshCw className="h-3 w-3" />
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>

          <div>
            {selectedPred || predictions[0] ? (
              <PredictionCard
                patientName={(selectedPred || predictions[0]).patient_name}
                predictedDischargeAt={(selectedPred || predictions[0]).predicted_discharge_at}
                predictedCleaningMinutes={(selectedPred || predictions[0]).predicted_cleaning_minutes}
                predictedBedReadyAt={(selectedPred || predictions[0]).predicted_bed_ready_at}
                confidenceLowerAt={(selectedPred || predictions[0]).confidence_lower_at}
                confidenceUpperAt={(selectedPred || predictions[0]).confidence_upper_at}
                confidenceScore={(selectedPred || predictions[0]).confidence_score}
                modelVersion={(selectedPred || predictions[0]).discharge_model_version}
                isDemonstration={(selectedPred || predictions[0]).is_demonstration}
                contributingFactors={(selectedPred || predictions[0]).contributing_factors}
              />
            ) : (
              <EmptyState title="Select a prediction" description="Click any row to view uncertainty intervals and contributing factors." />
            )}
          </div>
        </div>
      )}

      {tab === 'models' && (
        <div className="space-y-6">
          {hasPermission('ml:manage') && (
            <Card className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-sm font-semibold">Admin ML Dataset & Retraining Pipeline</h3>
                  <p className="text-xs text-[#71717A]">
                    Upload de-identified historical CSVs or retrain on synthetic + observed hospital outcomes using chronological validation.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={uploadType}
                    onChange={(e) => setUploadType(e.target.value as 'admissions' | 'cleaning')}
                    className="rounded-full bg-[#F5F5F7] px-3.5 py-2 text-xs font-semibold"
                  >
                    <option value="admissions">Admissions CSV</option>
                    <option value="cleaning">Cleaning CSV</option>
                  </select>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-black/[0.1] bg-white px-4 py-2 text-xs font-semibold shadow-xs hover:bg-[#F5F5F7]">
                    <Upload className="h-3.5 w-3.5" /> Upload CSV
                    <input type="file" accept=".csv" className="hidden" onChange={handleCsvUpload} />
                  </label>
                  <Button onClick={() => retrainMutation.mutate()} disabled={retrainMutation.isPending}>
                    <Cpu className="h-4 w-4" />
                    {retrainMutation.isPending ? 'Training Models...' : 'Retrain & Evaluate Models'}
                  </Button>
                </div>
              </div>
            </Card>
          )}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <h3 className="text-sm font-semibold">Registered Model Versions</h3>
              <div className="mt-3 space-y-2.5">
                {models.map((m) => (
                  <div
                    key={m.id}
                    className="flex items-center justify-between rounded-2xl bg-[#F5F5F7] p-3.5 text-xs"
                  >
                    <div>
                      <div className="flex items-center gap-2 font-semibold">
                        <BrainCircuit className="h-4 w-4 text-[#047857]" />
                        {m.version_tag}
                        {m.is_active && (
                          <Badge className="border-[#A7F3D0] bg-[#ECFDF5] text-[#065F46]">Active</Badge>
                        )}
                      </div>
                      <div className="mt-1 text-[#71717A]">
                        {m.algorithm} - {m.model_type} - {m.training_records_count} records
                      </div>
                    </div>
                    <div className="text-right font-mono">
                      <div className="font-semibold">MAE: {m.mae_hours ?? '-'}h</div>
                      <div className="text-[#71717A]">R2: {m.r2_score ?? '-'}</div>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            {activeDischargeModel?.metrics_json?.comparison && (
              <Card className="p-5">
                <h3 className="text-sm font-semibold">Model Validation Comparison (Discharge Duration)</h3>
                <p className="text-xs text-[#71717A]">Chronological 80/20 holdout evaluation</p>
                <table className="mt-3 w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-black/[0.06] text-[#71717A]">
                      <th className="py-2 pr-3">Algorithm</th>
                      <th className="py-2 pr-3">MAE (h)</th>
                      <th className="py-2 pr-3">RMSE (h)</th>
                      <th className="py-2">R2</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-black/[0.05]">
                    {activeDischargeModel.metrics_json.comparison.map((c) => (
                      <tr key={c.algorithm}>
                        <td className="py-2.5 pr-3 font-medium">{c.algorithm}</td>
                        <td className="py-2.5 pr-3 font-mono">{c.mae}</td>
                        <td className="py-2.5 pr-3 font-mono">{c.rmse}</td>
                        <td className="py-2.5 font-mono">{c.r2}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
