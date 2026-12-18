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
        badge: 'bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#10B981]',
      }
    case 'Occupied':
      return {
        badge: 'bg-[#F0FDFA] text-[#0F766E] border-[#99F6E4]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#0D9488]',
      }
    case 'Discharge Pending':
      return {
        badge: 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#D97706]',
      }
    case 'Awaiting Cleaning':
    case 'Cleaning in Progress':
      return {
        badge: 'bg-[#FFF7ED] text-[#C2410C] border-[#FED7AA]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#EA580C]',
      }
    case 'Under Maintenance':
      return {
        badge: 'bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#DC2626]',
      }
    case 'Reserved':
      return {
        badge: 'bg-[#F2EFE9] text-[#57534E] border-[#D6D3CD]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#78716C]',
      }
    default:
      return {
        badge: 'bg-[#F2EFE9] text-[#57534E] border-[#E7E2D8]',
        cardAccent: 'ring-1 ring-[#E7E2D8]',
        dot: 'bg-[#78716C]',
      }
  }
}

export function getPriorityBadge(priority: string): string {
  switch (priority) {
    case 'Emergency':
      return 'bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]'
    case 'Urgent':
      return 'bg-[#FFF7ED] text-[#C2410C] border-[#FED7AA]'
    case 'Standard':
      return 'bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]'
    default:
      return 'bg-[#F2EFE9] text-[#57534E] border-[#D6D3CD]'
  }
}
