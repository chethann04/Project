import { BedDouble, Clock, User } from 'lucide-react'
import type { Bed } from '@/types'
import { Badge } from '@/components/ui/Primitives'
import { cn, formatDateTime, getBedStatusStyle } from '@/utils/formatters'

export function BedStatusCard({
  bed,
  onClick,
}: {
  bed: Bed
  onClick: (bed: Bed) => void
}) {
  const style = getBedStatusStyle(bed.status)
  return (
    <button
      type="button"
      onClick={() => onClick(bed)}
      className={cn(
        'w-full rounded-[22px] bg-white p-4 text-left shadow-[0_1px_2px_rgba(16,24,40,0.03),0_4px_12px_rgba(16,24,40,0.03)] transition-all duration-150 hover:-translate-y-0.5 hover:shadow-[0_8px_24px_rgba(16,24,40,0.07)] active:scale-[0.98]',
        style.cardAccent
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-mono text-xs font-semibold text-[#111827]">
          <BedDouble className="h-3.5 w-3.5 text-[#6B7280]" />
          {bed.bed_code}
        </div>
        <span className="rounded-full bg-[#F5F6F8] px-2 py-0.5 text-[10px] font-medium text-[#6B7280]">
          {bed.bed_category}
        </span>
      </div>

      <div className="mt-2.5">
        <Badge className={style.badge}>
          <span className={cn('h-1.5 w-1.5 rounded-full', style.dot)} />
          {bed.status}
        </Badge>
      </div>

      <div className="mt-3 space-y-1 text-xs text-[#6B7280]">
        <div className="truncate font-medium text-[#374151]">
          {bed.ward_name} - Rm {bed.room_number}
        </div>
        {bed.current_patient_name ? (
          <div className="flex items-center gap-1.5 truncate font-medium text-[#111827]">
            <User className="h-3 w-3 shrink-0 text-[#1D3557]" />
            <span className="truncate">{bed.current_patient_name}</span>
          </div>
        ) : (
          <div className="text-[11px] text-[#9CA3AF]">No active occupant</div>
        )}
        {bed.predicted_bed_ready_at && (
          <div className="flex items-center gap-1 text-[11px] font-medium text-[#2A6F68]">
            <Clock className="h-3 w-3 shrink-0" />
            <span>Ready est: {formatDateTime(bed.predicted_bed_ready_at)}</span>
          </div>
        )}
      </div>
    </button>
  )
}
