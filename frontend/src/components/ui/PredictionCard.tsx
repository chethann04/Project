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
    <Card className="overflow-hidden border border-black/[0.08] bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#0D9488] text-white shadow-[0_2px_8px_rgba(13,148,136,0.2)]">
            <BrainCircuit className="h-5 w-5" />
          </div>
          <div>
            <h4 className="text-sm font-semibold tracking-tight text-[#111111]">
              AI Bed Turnover Estimate
            </h4>
            <p className="text-xs text-[#71717A]">
              {patientName} - {modelVersion}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          {isDemonstration && (
            <Badge className="border-[#E4E4E7] bg-[#F4F4F5] text-[#3F3F46]">
              Synthetic Demo Model
            </Badge>
          )}
          <Badge className="border-[#BFDBFE] bg-[#EFF6FF] text-[#1D4ED8]">
            Confidence {Math.round(confidenceScore * 100)}%
          </Badge>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        <div className="rounded-2xl bg-[#F5F5F7] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#71717A]">
            Expected Discharge
          </p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-[#111111]">
            {formatDateTime(predictedDischargeAt)}
          </p>
        </div>
        <div className="rounded-2xl bg-[#F5F5F7] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#71717A]">
            Est. Cleaning Time
          </p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-[#111111]">
            {predictedCleaningMinutes} minutes
          </p>
        </div>
        <div className="rounded-2xl border border-[#99F6E4] bg-[#F0FDFA] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#0F766E]">
            Expected Bed Ready
          </p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-[#0F766E]">
            {formatDateTime(predictedBedReadyAt)}
          </p>
        </div>
      </div>

      <div className="mt-3.5 flex items-center gap-2 rounded-2xl bg-[#EFF6FF] px-3.5 py-2 text-xs text-[#1E3A8A]">
        <Clock className="h-3.5 w-3.5 text-[#007AFF]" />
        <span>
          <strong>Prediction Interval:</strong> {formatTimeRange(confidenceLowerAt, confidenceUpperAt)}
        </span>
      </div>

      {contributingFactors.length > 0 && (
        <div className="mt-4 rounded-2xl bg-[#FAFAFA] p-3.5">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#71717A]">
            Key Contributing Factors
          </p>
          <ul className="mt-2 divide-y divide-black/[0.05]">
            {contributingFactors.map((f, idx) => (
              <li key={idx} className="flex items-center justify-between py-1.5 text-xs text-[#27272A]">
                <span>{f.label}</span>
                <span
                  className={
                    f.impact_hours > 0.25
                      ? 'font-mono font-semibold text-[#9A3412]'
                      : f.impact_hours < -0.25
                        ? 'font-mono font-semibold text-[#14532D]'
                        : 'font-mono text-[#71717A]'
                  }
                >
                  {f.impact_hours > 0 ? `+${f.impact_hours}h` : `${f.impact_hours}h`}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-3.5 flex items-start gap-2 rounded-2xl border border-black/[0.06] bg-[#FAFAFA] px-3.5 py-2.5 text-[11px] text-[#52525B]">
        <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#111111]" />
        <span>
          Operational planning estimate only - not a guaranteed discharge time. Attending physician retains sole clinical authority over discharge decisions.
        </span>
      </div>
    </Card>
  )
}
