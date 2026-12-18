import type { Bed } from '@/types'
import { cn, formatDateTime, getBedStatusStyle } from '@/utils/formatters'

export function BedStatusCard({
  bed,
  onClick,
  delayMs = 0,
}: {
  bed: Bed
  onClick: (bed: Bed) => void
  delayMs?: number
}) {
  const style = getBedStatusStyle(bed.status)

  return (
    <button
      type="button"
      onClick={() => onClick(bed)}
      style={{ animationDelay: `${delayMs}ms` }}
      className={cn(
        'animate-ios-enter flex w-full flex-col justify-between rounded-[22px] bg-white p-4.5 text-left ring-1 ring-[#E7E2D8] shadow-[0_1px_2px_rgba(28,25,23,0.03)] transition-all duration-150 hover:-translate-y-0.5 hover:ring-[#047857]/35 hover:shadow-[0_10px_24px_rgba(28,25,23,0.07)] active:scale-[0.98]'
      )}
    >
      <div>
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#57534E]">
            <span className={cn('h-2 w-2 shrink-0 rounded-full', style.dot)} />
            {bed.status}
          </span>
          <span className="text-[11px] font-medium text-[#A8A29E]">{bed.bed_category}</span>
        </div>

        <div className="mt-3">
          <div className="truncate text-[15px] font-semibold tracking-tight text-[#1C1917]">
            {bed.bed_code}
          </div>
          <div className="mt-0.5 truncate text-xs text-[#78716C]">
            {bed.ward_name} · Rm {bed.room_number}
          </div>
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between gap-2 border-t border-[#F2EFE9] pt-3">
        <span
          className={cn(
            'truncate text-xs',
            bed.current_patient_name ? 'font-medium text-[#1C1917]' : 'text-[#A8A29E]'
          )}
        >
          {bed.current_patient_name || 'Unassigned'}
        </span>
        {bed.predicted_bed_ready_at && (
          <span className="shrink-0 text-[11px] font-medium tabular-nums text-[#78716C]">
            {formatDateTime(bed.predicted_bed_ready_at)}
          </span>
        )}
      </div>
    </button>
  )
}
