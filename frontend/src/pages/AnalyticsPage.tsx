import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, Clock, Download, FileSpreadsheet, FileText, TrendingUp } from 'lucide-react'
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
import { apiDownload, apiRequest } from '@/services/api'
import { useToast } from '@/components/ui/Toast'
import { Button, Card, ErrorBanner, KpiCard, Skeleton } from '@/components/ui/Primitives'
import { formatDateTime } from '@/utils/formatters'
import type { Department } from '@/types'

interface OccupancyAnalytics {
  summary: {
    overall_occupancy_pct: number
    avg_length_of_stay_hours: number
    bed_turnover_rate: number
    avg_cleaning_minutes: number
    avg_discharge_variance_hours: number
    total_discharges_period: number
    total_beds: number
  }
  department_utilization: Array<{
    department_id: number
    department_name: string
    total_beds: number
    occupied_beds: number
    available_beds: number
    occupancy_pct: number
    avg_cleaning_minutes: number
    discharges_count: number
  }>
  daily_trends: Array<{
    date: string
    admissions: number
    discharges: number
    occupancy_pct: number
  }>
}

interface TurnoverAnalytics {
  peak_admission_periods: Array<{ hour: string; admissions: number }>
}

interface PredictionPerf {
  live_observed_mae_hours: number | null
  observed_samples: number
  predicted_vs_actual: Array<{
    mrn: string
    department_name: string
    predicted_discharge_at: string
    actual_discharge_at: string
    variance_hours: number
    abs_error_hours: number
  }>
  active_discharge_model?: {
    version_tag: string
    algorithm: string
    mae_hours: number
    rmse_hours: number
    r2_score: number
    is_synthetic_trained: boolean
  } | null
}

export function AnalyticsPage() {
  const { showToast } = useToast()
  const [deptId, setDeptId] = useState('')
  const [days, setDays] = useState(30)

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const queryParams = `days=${days}${deptId ? `&department_id=${deptId}` : ''}`

  const { data: occ, isLoading, error, refetch } = useQuery({
    queryKey: ['analytics-occ', deptId, days],
    queryFn: () => apiRequest<OccupancyAnalytics>(`/analytics/occupancy?${queryParams}`),
  })

  const { data: turnover } = useQuery({
    queryKey: ['analytics-turnover', deptId, days],
    queryFn: () => apiRequest<TurnoverAnalytics>(`/analytics/turnover?${queryParams}`),
  })

  const { data: perf } = useQuery({
    queryKey: ['analytics-perf', deptId],
    queryFn: () =>
      apiRequest<PredictionPerf>(`/analytics/prediction-performance${deptId ? `?department_id=${deptId}` : ''}`),
  })

  const handleExport = async (format: 'csv' | 'pdf') => {
    try {
      await apiDownload(`/analytics/export?format=${format}&${queryParams}`, `bedflow_analytics_report.${format}`)
      showToast(`Exported ${format.toUpperCase()} analytics report.`)
    } catch {
      showToast('Report export failed.', 'error')
    }
  }

  if (isLoading) return <Skeleton className="h-96" />
  if (error || !occ) return <ErrorBanner message="Failed to load analytics data." onRetry={() => void refetch()} />

  return (
    <div className="space-y-6">
      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={deptId}
            onChange={(e) => setDeptId(e.target.value)}
            className="rounded-full bg-[#F5F5F7] px-3.5 py-2 text-xs font-semibold text-[#111111]"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-full bg-[#F5F5F7] px-3.5 py-2 text-xs font-semibold text-[#111111]"
          >
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void handleExport('csv')}>
            <FileSpreadsheet className="h-4 w-4" /> Export CSV
          </Button>
          <Button variant="primary" size="sm" onClick={() => void handleExport('pdf')}>
            <FileText className="h-4 w-4" /> Export PDF <Download className="h-3.5 w-3.5" />
          </Button>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard delayMs={0} title="Occupancy Rate" value={`${occ.summary.overall_occupancy_pct}%`} icon={<Activity className="h-5 w-5" />} />
        <KpiCard delayMs={45} title="Avg Length of Stay" value={`${occ.summary.avg_length_of_stay_hours}h`} icon={<Clock className="h-5 w-5" />} />
        <KpiCard delayMs={90} title="Bed Turnover Rate" value={`${occ.summary.bed_turnover_rate}x`} subtitle="Discharges / Bed" icon={<TrendingUp className="h-5 w-5" />} />
        <KpiCard delayMs={135} title="Avg Cleaning Time" value={`${occ.summary.avg_cleaning_minutes}m`} icon={<Clock className="h-5 w-5" />} accentClass="bg-[#FFF7ED] text-[#9A3412]" />
        <KpiCard
          delayMs={180}
          title="Observed Pred. MAE"
          value={perf?.live_observed_mae_hours !== null && perf?.live_observed_mae_hours !== undefined ? `${perf.live_observed_mae_hours}h` : '-'}
          subtitle={`${perf?.observed_samples ?? 0} completed cases`}
          icon={<Activity className="h-5 w-5" />}
          accentClass="bg-[#F4F4F5] text-[#111111]"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card style={{ animationDelay: '180ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight">14-Day Occupancy & Turnover Trend</h3>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={occ.daily_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#71717A' }} />
                <YAxis tick={{ fontSize: 11, fill: '#71717A' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="occupancy_pct" name="Occupancy %" stroke="#18181B" strokeWidth={2.5} />
                <Line type="monotone" dataKey="discharges" name="Discharges" stroke="#16A34A" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card style={{ animationDelay: '240ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight">Peak Admission Periods (By Hour UTC)</h3>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={turnover?.peak_admission_periods || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" />
                <XAxis dataKey="hour" tick={{ fontSize: 10, fill: '#71717A' }} interval={2} />
                <YAxis tick={{ fontSize: 11, fill: '#71717A' }} />
                <Tooltip />
                <Bar dataKey="admissions" name="Admissions" fill="#18181B" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card style={{ animationDelay: '280ms' }} className="overflow-x-auto p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold tracking-tight">Predicted vs Actual Discharge Timestamp Comparison</h3>
            <p className="text-xs text-[#71717A]">
              Completed synthetic/historical discharges evaluated against model predictions for continuous calibration
            </p>
          </div>
          {perf?.active_discharge_model && (
            <div className="rounded-full bg-[#F5F5F7] px-3.5 py-1.5 text-xs text-[#52525B]">
              Active Model: <strong>{perf.active_discharge_model.algorithm}</strong> ({perf.active_discharge_model.version_tag}) - Val MAE: {perf.active_discharge_model.mae_hours}h - R2: {perf.active_discharge_model.r2_score}
            </div>
          )}
        </div>

        <table className="mt-4 w-full text-left text-xs">
          <thead>
            <tr className="border-b border-black/[0.06] text-[#71717A]">
              <th className="py-2 pr-3">Patient MRN</th>
              <th className="py-2 pr-3">Department</th>
              <th className="py-2 pr-3">Predicted Discharge</th>
              <th className="py-2 pr-3">Actual Discharge</th>
              <th className="py-2">Variance (Hours)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-black/[0.05]">
            {(perf?.predicted_vs_actual || []).slice(0, 12).map((row, i) => (
              <tr key={`${row.mrn}-${i}`}>
                <td className="py-2.5 pr-3 font-mono font-semibold">{row.mrn}</td>
                <td className="py-2.5 pr-3">{row.department_name}</td>
                <td className="py-2.5 pr-3 tabular-nums">{formatDateTime(row.predicted_discharge_at)}</td>
                <td className="py-2.5 pr-3 tabular-nums">{formatDateTime(row.actual_discharge_at)}</td>
                <td className="py-2.5 font-mono">
                  <span className={row.abs_error_hours <= 4 ? 'font-semibold text-[#14532D]' : 'font-semibold text-[#9A3412]'}>
                    {row.variance_hours > 0 ? `+${row.variance_hours}h` : `${row.variance_hours}h`}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
