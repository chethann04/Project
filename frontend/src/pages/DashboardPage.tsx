import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  AlertTriangle,
  BedDouble,
  CheckCircle2,
  Clock,
  Droplets,
  TrendingUp,
  Wrench,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest } from '@/services/api'
import type { Department } from '@/types'
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  KpiCard,
  Skeleton,
} from '@/components/ui/Primitives'
import { formatDateTime, getPriorityBadge } from '@/utils/formatters'

interface DashboardOverview {
  hospital_name: string
  kpis: {
    total_beds: number
    occupied_beds: number
    available_beds: number
    beds_under_cleaning: number
    beds_under_maintenance: number
    reserved_beds: number
    discharge_pending_beds: number
    expected_discharges_today: number
    predicted_bed_availability_24h: number
    occupancy_percentage: number
  }
  department_occupancy: Array<{
    department_id: number
    department_name: string
    total: number
    occupied: number
    available: number
    cleaning: number
    maintenance: number
    occupancy_pct: number
  }>
  predicted_discharge_timeline: Array<{
    prediction_id: number
    admission_id: number
    patient_name: string
    mrn: string
    bed_code: string
    department_name: string
    predicted_discharge_at: string
    predicted_cleaning_minutes: number
    predicted_bed_ready_at: string
    confidence_score: number
  }>
  availability_next_24h: Array<{
    label: string
    projected_available: number
    projected_occupied: number
  }>
  weekly_turnover_trends: Array<{
    day: string
    admissions: number
    discharges: number
  }>
  upcoming_admissions: Array<{
    request_id: number
    patient_name: string
    department_name: string
    priority: string
    preferred_bed_category: string
    estimated_wait_minutes: number | null
  }>
  beds_requiring_attention: Array<{
    bed_id: number
    bed_code: string
    department_name: string
    issue: string
    status: string
    priority: string
  }>
  high_demand_alerts: Array<{
    department_id: number
    department_name: string
    occupancy_pct: number
    available_beds: number
    severity: string
    message: string
  }>
}

export function DashboardPage() {
  const [selectedDept, setSelectedDept] = useState<string>('')

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard-overview', selectedDept],
    queryFn: () =>
      apiRequest<DashboardOverview>(
        `/dashboard/overview${selectedDept ? `?department_id=${selectedDept}` : ''}`
      ),
    refetchInterval: 30000,
  })

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Skeleton className="h-80" />
          <Skeleton className="h-80" />
        </div>
      </div>
    )
  }

  if (error || !data) {
    return <ErrorBanner message="Failed to load hospital dashboard overview." onRetry={() => void refetch()} />
  }

  const { kpis } = data

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold tracking-tight text-[#0F172A]">
            {data.hospital_name} - Live Operations
          </h2>
          <p className="text-xs text-[#64748B]">
            Real-time bed capacity paired with AI turnover predictions (planning estimates only).
          </p>
        </div>
        <select
          value={selectedDept}
          onChange={(e) => setSelectedDept(e.target.value)}
          className="rounded-full border border-[#E2E8F0] bg-white px-4 py-2 text-xs font-semibold text-[#0F172A] shadow-xs focus:border-[#4F46E5] focus:outline-none"
          aria-label="Filter dashboard by department"
        >
          <option value="">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={String(d.id)}>
              {d.name}
            </option>
          ))}
        </select>
      </div>

      {data.high_demand_alerts.length > 0 && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {data.high_demand_alerts.map((alert, idx) => (
            <div
              key={alert.department_id}
              style={{ animationDelay: `${idx * 60}ms` }}
              className="animate-ios-enter flex items-center gap-3 rounded-[20px] border border-[#FED7AA] bg-[#FFF7ED] px-4 py-3 text-sm text-[#C2410C]"
            >
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-[#F97316]">
                <AlertTriangle className="h-4 w-4" />
              </div>
              <div className="text-xs">
                <span className="font-semibold">High-Demand Alert:</span> {alert.message}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Staggered KPI Arrival Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          delayMs={0}
          title="Total Beds"
          value={kpis.total_beds}
          subtitle={`${kpis.reserved_beds} reserved`}
          icon={<BedDouble className="h-5 w-5" />}
          accentClass="bg-[#F1F5F9] text-[#475569]"
        />
        <KpiCard
          delayMs={45}
          title="Occupied Beds"
          value={kpis.occupied_beds}
          subtitle={`${kpis.discharge_pending_beds} discharge pending`}
          icon={<Activity className="h-5 w-5" />}
          accentClass="bg-[#EEF2FF] text-[#4F46E5]"
        />
        <KpiCard
          delayMs={90}
          title="Available Beds"
          value={kpis.available_beds}
          subtitle="Ready for immediate assignment"
          icon={<CheckCircle2 className="h-5 w-5" />}
          accentClass="bg-[#ECFDF5] text-[#047857]"
        />
        <KpiCard
          delayMs={135}
          title="Beds Under Cleaning"
          value={kpis.beds_under_cleaning}
          subtitle="Awaiting or in sanitization"
          icon={<Droplets className="h-5 w-5" />}
          accentClass="bg-[#FFF7ED] text-[#C2410C]"
        />
        <KpiCard
          delayMs={180}
          title="Beds Under Maintenance"
          value={kpis.beds_under_maintenance}
          subtitle="Biomedical / engineering hold"
          icon={<Wrench className="h-5 w-5" />}
          accentClass="bg-[#FFF1F2] text-[#BE123C]"
        />
        <KpiCard
          delayMs={225}
          title="Expected Discharges Today"
          value={kpis.expected_discharges_today}
          subtitle="AI-estimated within 24h"
          icon={<Clock className="h-5 w-5" />}
          accentClass="bg-[#FFFBEB] text-[#B45309]"
        />
        <KpiCard
          delayMs={270}
          title="Predicted Bed Availability"
          value={kpis.predicted_bed_availability_24h}
          subtitle="Projected open capacity (24h)"
          icon={<TrendingUp className="h-5 w-5" />}
          accentClass="bg-[#ECFEFF] text-[#0891B2]"
        />
        <KpiCard
          delayMs={315}
          title="Bed Occupancy %"
          value={`${kpis.occupancy_percentage}%`}
          subtitle={kpis.occupancy_percentage >= 85 ? 'High utilization zone' : 'Healthy operating buffer'}
          icon={<Activity className="h-5 w-5" />}
          accentClass={
            kpis.occupancy_percentage >= 85
              ? 'bg-[#FFF1F2] text-[#BE123C]'
              : 'bg-[#EEF2FF] text-[#4F46E5]'
          }
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card style={{ animationDelay: '180ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight text-[#0F172A]">
            Department-Wise Bed Occupancy
          </h3>
          <p className="text-xs text-[#64748B]">Occupied, available, and cleaning beds across units</p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.department_occupancy}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="department_name" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="occupied" name="Occupied" stackId="a" fill="#4F46E5" />
                <Bar dataKey="cleaning" name="Cleaning" stackId="a" fill="#F97316" />
                <Bar dataKey="available" name="Available" stackId="a" fill="#10B981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card style={{ animationDelay: '240ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight text-[#0F172A]">
            Expected Bed Availability (Next 24 Hours)
          </h3>
          <p className="text-xs text-[#64748B]">
            Cumulative projected bed readiness accounting for discharge + sanitization time
          </p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.availability_next_24h}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="projected_available"
                  name="Projected Available"
                  stroke="#0891B2"
                  fill="#0891B2"
                  fillOpacity={0.16}
                />
                <Area
                  type="monotone"
                  dataKey="projected_occupied"
                  name="Projected Occupied"
                  stroke="#4F46E5"
                  fill="#4F46E5"
                  fillOpacity={0.1}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Card style={{ animationDelay: '280ms' }} className="p-5 xl:col-span-2">
          <div>
            <h3 className="text-sm font-semibold tracking-tight text-[#0F172A]">
              Predicted Discharge & Bed-Ready Timeline
            </h3>
            <p className="text-xs text-[#64748B]">
              Upcoming turnovers sorted by earliest predicted discharge (not guaranteed)
            </p>
          </div>
          <div className="mt-4 overflow-x-auto">
            {data.predicted_discharge_timeline.length === 0 ? (
              <EmptyState title="No active predictions" description="Active inpatient predictions will appear here." />
            ) : (
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                    <th className="py-2 pr-3 font-semibold">Patient</th>
                    <th className="py-2 pr-3 font-semibold">Bed / Dept</th>
                    <th className="py-2 pr-3 font-semibold">Predicted Discharge</th>
                    <th className="py-2 pr-3 font-semibold">Clean Est.</th>
                    <th className="py-2 font-semibold">Bed Ready Est.</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F1F5F9]">
                  {data.predicted_discharge_timeline.map((item) => (
                    <tr key={item.prediction_id}>
                      <td className="py-3 pr-3">
                        <div className="font-semibold text-[#0F172A]">{item.patient_name}</div>
                        <div className="text-[11px] text-[#64748B]">{item.mrn}</div>
                      </td>
                      <td className="py-3 pr-3">
                        <div className="font-mono font-semibold text-[#4F46E5]">{item.bed_code}</div>
                        <div className="text-[11px] text-[#64748B]">{item.department_name}</div>
                      </td>
                      <td className="py-3 pr-3 tabular-nums text-[#334155]">
                        {formatDateTime(item.predicted_discharge_at)}
                      </td>
                      <td className="py-3 pr-3 font-medium text-[#C2410C]">
                        {item.predicted_cleaning_minutes}m
                      </td>
                      <td className="py-3 font-semibold tabular-nums text-[#0891B2]">
                        {formatDateTime(item.predicted_bed_ready_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </Card>

        <Card style={{ animationDelay: '320ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight text-[#0F172A]">
            Weekly Bed Turnover Trend
          </h3>
          <p className="text-xs text-[#64748B]">7-day admissions vs completed discharges</p>
          <div className="mt-4 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.weekly_turnover_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="day" tick={{ fontSize: 10, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="admissions" name="Admissions" fill="#4F46E5" radius={[5, 5, 0, 0]} />
                <Bar dataKey="discharges" name="Discharges" fill="#0891B2" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card style={{ animationDelay: '360ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight text-[#0F172A]">
            Beds Requiring Immediate Attention
          </h3>
          <div className="mt-3 space-y-2">
            {data.beds_requiring_attention.length === 0 ? (
              <p className="text-xs text-[#64748B]">No urgent cleaning or maintenance holds right now.</p>
            ) : (
              data.beds_requiring_attention.map((b) => (
                <div
                  key={`${b.bed_id}-${b.issue}`}
                  className="flex items-center justify-between rounded-2xl bg-[#F7F8FC] px-4 py-3 text-xs"
                >
                  <div>
                    <span className="font-mono font-semibold text-[#0F172A]">
                      {b.bed_code}
                    </span>{' '}
                    <span className="text-[#64748B]">({b.department_name})</span>
                    <div className="mt-0.5 text-[#475569]">{b.issue}</div>
                  </div>
                  <Badge className={getPriorityBadge(b.priority === 'High' ? 'Emergency' : 'Standard')}>
                    {b.status}
                  </Badge>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card style={{ animationDelay: '400ms' }} className="p-5">
          <h3 className="text-sm font-semibold tracking-tight text-[#0F172A]">
            Upcoming Admissions Queue
          </h3>
          <div className="mt-3 space-y-2">
            {data.upcoming_admissions.length === 0 ? (
              <p className="text-xs text-[#64748B]">No patients currently waiting for bed placement.</p>
            ) : (
              data.upcoming_admissions.map((req) => (
                <div
                  key={req.request_id}
                  className="flex items-center justify-between rounded-2xl bg-[#F7F8FC] px-4 py-3 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#0F172A]">{req.patient_name}</div>
                    <div className="mt-0.5 text-[#64748B]">
                      {req.department_name} - {req.preferred_bed_category} bed
                    </div>
                  </div>
                  <div className="text-right">
                    <Badge className={getPriorityBadge(req.priority)}>{req.priority}</Badge>
                    {req.estimated_wait_minutes !== null && (
                      <div className="mt-1 text-[11px] tabular-nums text-[#64748B]">
                        Est. wait: {req.estimated_wait_minutes}m
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
