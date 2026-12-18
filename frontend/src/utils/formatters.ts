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
        badge: 'bg-[#F4FBF7] text-[#14532D] border-[#D1FAE5]',
        cardAccent: 'ring-1 ring-black/[0.06]',
        dot: 'bg-[#16A34A]',
      }
    case 'Occupied':
      return {
        badge: 'bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]',
        cardAccent: 'ring-1 ring-black/[0.06]',
        dot: 'bg-[#007AFF]',
      }
    case 'Discharge Pending':
      return {
        badge: 'bg-[#FFFBEB] text-[#92400E] border-[#FDE68A]',
        cardAccent: 'ring-1 ring-black/[0.06]',
        dot: 'bg-[#D97706]',
      }
    case 'Awaiting Cleaning':
    case 'Cleaning in Progress':
      return {
        badge: 'bg-[#FFF7ED] text-[#9A3412] border-[#FED7AA]',
        cardAccent: 'ring-1 ring-black/[0.06]',
        dot: 'bg-[#EA580C]',
      }
    case 'Under Maintenance':
      return {
        badge: 'bg-[#FEF2F2] text-[#991B1B] border-[#FECACA]',
        cardAccent: 'ring-1 ring-black/[0.06]',
        dot: 'bg-[#DC2626]',
      }
    case 'Reserved':
      return {
        badge: 'bg-[#F4F4F5] text-[#27272A] border-[#E4E4E7]',
        cardAccent: 'ring-1 ring-black/[0.06]',
        dot: 'bg-[#52525B]',
      }
    default:
      return {
        badge: 'bg-[#F4F4F5] text-[#3F3F46] border-[#E4E4E7]',
        cardAccent: 'ring-1 ring-black/[0.05]',
        dot: 'bg-[#71717A]',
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
      return 'bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]'
    default:
      return 'bg-[#F4F4F5] text-[#52525B] border-[#E4E4E7]'
  }
}
