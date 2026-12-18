import { BedDouble, Clock, User } from 'lucide-react'
import type { Bed } from '@/types'
import { Badge } from '@/components/ui/Primitives'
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
        'animate-ios-enter w-full rounded-[22px] bg-white p-4 text-left shadow-[0_2px_10px_rgba(15,23,42,0.03)] transition-all duration-150 hover:-translate-y-0.5 hover:shadow-[0_10px_24px_rgba(79,70,229,0.08)] active:scale-[0.98]',
        style.cardAccent
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-mono text-xs font-semibold text-[#0F172A]">
          <BedDouble className="h-3.5 w-3.5 text-[#64748B]" />
          {bed.bed_code}
        </div>
        <span className="rounded-full bg-[#F1F5F9] px-2 py-0.5 text-[10px] font-medium text-[#475569]">
          {bed.bed_category}
        </span>
      </div>

      <div className="mt-2.5">
        <Badge className={style.badge}>
          <span className={cn('h-1.5 w-1.5 rounded-full', style.dot)} />
          {bed.status}
        </Badge>
      </div>

      <div className="mt-3 space-y-1 text-xs text-[#64748B]">
        <div className="truncate font-medium text-[#334155]">
          {bed.ward_name} - Rm {bed.room_number}
        </div>
        {bed.current_patient_name ? (
          <div className="flex items-center gap-1.5 truncate font-medium text-[#0F172A]">
            <User className="h-3 w-3 shrink-0 text-[#4F46E5]" />
            <span className="truncate">{bed.current_patient_name}</span>
          </div>
        ) : (
          <div className="text-[11px] text-[#94A3B8]">No active occupant</div>
        )}
        {bed.predicted_bed_ready_at && (
          <div className="flex items-center gap-1 text-[11px] font-medium text-[#0891B2]">
            <Clock className="h-3 w-3 shrink-0" />
            <span>Ready est: {formatDateTime(bed.predicted_bed_ready_at)}</span>
          </div>
        )}
      </div>
    </button>
  )
}
