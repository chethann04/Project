import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '-'
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatTimeRange(lowerIso?: string | null, upperIso?: string | null): string {
  if (!lowerIso || !upperIso) return '-'
  const l = new Date(lowerIso)
  const u = new Date(upperIso)
  if (Number.isNaN(l.getTime()) || Number.isNaN(u.getTime())) return '-'
  const fmt = (d: Date) =>
    d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
  return `${fmt(l)} - ${fmt(u)}`
}

export function getBedStatusStyle(status: string): {
  badge: string
  cardAccent: string
  dot: string
} {
  switch (status) {
    case 'Available':
    case 'Ready for Assignment':
      return {
        badge: 'bg-[#ECFDF5] text-[#047857] border-[#A7F3D0]',
        cardAccent: 'ring-1 ring-[#A7F3D0]/80',
        dot: 'bg-[#10B981]',
      }
    case 'Occupied':
      return {
        badge: 'bg-[#EEF2FF] text-[#3730A3] border-[#C7D2FE]',
        cardAccent: 'ring-1 ring-[#C7D2FE]/90',
        dot: 'bg-[#4F46E5]',
      }
    case 'Discharge Pending':
      return {
        badge: 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]',
        cardAccent: 'ring-1 ring-[#FDE68A]/90',
        dot: 'bg-[#F59E0B]',
      }
    case 'Awaiting Cleaning':
    case 'Cleaning in Progress':
      return {
        badge: 'bg-[#FFF7ED] text-[#C2410C] border-[#FED7AA]',
        cardAccent: 'ring-1 ring-[#FED7AA]/90',
        dot: 'bg-[#F97316]',
      }
    case 'Under Maintenance':
      return {
        badge: 'bg-[#FFF1F2] text-[#BE123C] border-[#FECDD3]',
        cardAccent: 'ring-1 ring-[#FECDD3]/90',
        dot: 'bg-[#F43F5E]',
      }
    case 'Reserved':
      return {
        badge: 'bg-[#ECFEFF] text-[#0E7490] border-[#A5F3FC]',
        cardAccent: 'ring-1 ring-[#A5F3FC]/90',
        dot: 'bg-[#06B6D4]',
      }
    default:
      return {
        badge: 'bg-[#F1F5F9] text-[#475569] border-[#E2E8F0]',
        cardAccent: 'ring-1 ring-[#E2E8F0]',
        dot: 'bg-[#94A3B8]',
      }
  }
}

export function getPriorityBadge(priority: string): string {
  switch (priority) {
    case 'Emergency':
      return 'bg-[#FFF1F2] text-[#BE123C] border-[#FECDD3]'
    case 'Urgent':
      return 'bg-[#FFF7ED] text-[#C2410C] border-[#FED7AA]'
    case 'Standard':
      return 'bg-[#EEF2FF] text-[#3730A3] border-[#C7D2FE]'
    default:
      return 'bg-[#F1F5F9] text-[#475569] border-[#E2E8F0]'
  }
}
