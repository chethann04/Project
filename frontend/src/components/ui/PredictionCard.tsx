import { BrainCircuit, Clock, ShieldAlert } from 'lucide-react'
import { Badge, Card } from '@/components/ui/Primitives'
import { formatDateTime, formatTimeRange } from '@/utils/formatters'
import type { ContributingFactor } from '@/types'

export function PredictionCard({
  patientName,
  predictedDischargeAt,
  predictedCleaningMinutes,
  predictedBedReadyAt,
  confidenceLowerAt,
  confidenceUpperAt,
  confidenceScore,
  modelVersion,
  isDemonstration = true,
  contributingFactors = [],
}: {
  patientName: string
  predictedDischargeAt: string
  predictedCleaningMinutes: number
  predictedBedReadyAt: string
  confidenceLowerAt: string
  confidenceUpperAt: string
  confidenceScore: number
  modelVersion: string
  isDemonstration?: boolean
  contributingFactors?: ContributingFactor[]
}) {
  return (
    <Card className="overflow-hidden border border-black/[0.06] bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#1D3557] text-white">
            <BrainCircuit className="h-5 w-5" />
          </div>
          <div>
            <h4 className="text-sm font-semibold tracking-tight text-[#111827]">
              AI Bed Turnover Estimate
            </h4>
            <p className="text-xs text-[#6B7280]">
              {patientName} - {modelVersion}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          {isDemonstration && (
            <Badge className="border-[#D5E6E4] bg-[#EFF6F5] text-[#2A6F68]">
              Synthetic Demo Model
            </Badge>
          )}
          <Badge className="border-[#D3E0EE] bg-[#EFF4FA] text-[#1D3557]">
            Confidence {Math.round(confidenceScore * 100)}%
          </Badge>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        <div className="rounded-2xl bg-[#F5F6F8] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">
            Expected Discharge
          </p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-[#111827]">
            {formatDateTime(predictedDischargeAt)}
          </p>
        </div>
        <div className="rounded-2xl bg-[#FDF3EC] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9C4A1A]">
            Est. Cleaning Time
          </p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-[#9C4A1A]">
            {predictedCleaningMinutes} minutes
          </p>
        </div>
        <div className="rounded-2xl bg-[#EEF7F2] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#1E6B47]">
            Expected Bed Ready
          </p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-[#1E6B47]">
            {formatDateTime(predictedBedReadyAt)}
          </p>
        </div>
      </div>

      <div className="mt-3.5 flex items-center gap-2 rounded-2xl bg-[#F5F6F8] px-3.5 py-2 text-xs text-[#374151]">
        <Clock className="h-3.5 w-3.5 text-[#1D3557]" />
        <span>
          <strong>Prediction Interval:</strong> {formatTimeRange(confidenceLowerAt, confidenceUpperAt)}
        </span>
      </div>

      {contributingFactors.length > 0 && (
        <div className="mt-4 rounded-2xl bg-[#FAFAFB] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#6B7280]">
            Key Contributing Factors
          </p>
          <ul className="mt-2 divide-y divide-black/[0.05]">
            {contributingFactors.map((f, idx) => (
              <li key={idx} className="flex items-center justify-between py-1.5 text-xs text-[#374151]">
                <span>{f.label}</span>
                <span
                  className={
                    f.impact_hours > 0.25
                      ? 'font-mono font-semibold text-[#9C4A1A]'
                      : f.impact_hours < -0.25
                        ? 'font-mono font-semibold text-[#1E6B47]'
                        : 'font-mono text-[#6B7280]'
                  }
                >
                  {f.impact_hours > 0 ? `+${f.impact_hours}h` : `${f.impact_hours}h`}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-3.5 flex items-start gap-2 rounded-2xl bg-[#FBF7EB] px-3.5 py-2.5 text-[11px] text-[#7A5612]">
        <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#8A6116]" />
        <span>
          Operational planning estimate only - not a guaranteed discharge time. Attending physician retains sole clinical authority over discharge decisions.
        </span>
      </div>
    </Card>
  )
}
