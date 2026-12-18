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
  const dotClass = bed.status === 'Occupied' ? 'bg-[#111111]' : style.dot

  return (
    <button
      type="button"
      onClick={() => onClick(bed)}
      style={{ animationDelay: `${delayMs}ms` }}
      className={cn(
        'animate-ios-enter flex w-full flex-col justify-between rounded-[22px] bg-white p-4.5 text-left ring-1 ring-black/[0.06] shadow-[0_1px_2px_rgba(0,0,0,0.03)] transition-all duration-150 hover:-translate-y-0.5 hover:ring-black/[0.12] hover:shadow-[0_10px_24px_rgba(0,0,0,0.06)] active:scale-[0.98]'
      )}
    >
      <div>
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#52525B]">
            <span className={cn('h-2 w-2 shrink-0 rounded-full', dotClass)} />
            {bed.status}
          </span>
          <span className="text-[11px] font-medium text-[#A1A1AA]">{bed.bed_category}</span>
        </div>

        <div className="mt-3">
          <div className="truncate text-[15px] font-semibold tracking-tight text-[#111111]">
            {bed.bed_code}
          </div>
          <div className="mt-0.5 truncate text-xs text-[#71717A]">
            {bed.ward_name} · Rm {bed.room_number}
          </div>
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between gap-2 border-t border-black/[0.05] pt-3">
        <span
          className={cn(
            'truncate text-xs',
            bed.current_patient_name ? 'font-medium text-[#111111]' : 'text-[#A1A1AA]'
          )}
        >
          {bed.current_patient_name || 'Unassigned'}
        </span>
        {bed.predicted_bed_ready_at && (
          <span className="shrink-0 text-[11px] font-medium tabular-nums text-[#71717A]">
            {formatDateTime(bed.predicted_bed_ready_at)}
          </span>
        )}
      </div>
    </button>
  )
}
