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
        badge: 'bg-[#EEF7F2] text-[#1E6B47] border-[#D1EADF]',
        cardAccent: 'ring-1 ring-[#D1EADF]',
        dot: 'bg-[#2E8B57]',
      }
    case 'Occupied':
      return {
        badge: 'bg-[#EFF4FA] text-[#1D3557] border-[#D3E0EE]',
        cardAccent: 'ring-1 ring-[#D8E2EE]',
        dot: 'bg-[#335C81]',
      }
    case 'Discharge Pending':
      return {
        badge: 'bg-[#FBF7EB] text-[#8A6116] border-[#EFE2B8]',
        cardAccent: 'ring-1 ring-[#EFE2B8]',
        dot: 'bg-[#B8860B]',
      }
    case 'Awaiting Cleaning':
    case 'Cleaning in Progress':
      return {
        badge: 'bg-[#FDF3EC] text-[#9C4A1A] border-[#F4D8C4]',
        cardAccent: 'ring-1 ring-[#F4D8C4]',
        dot: 'bg-[#C96A2B]',
      }
    case 'Under Maintenance':
      return {
        badge: 'bg-[#FDF0F0] text-[#9B2C2C] border-[#F5CECE]',
        cardAccent: 'ring-1 ring-[#F5CECE]',
        dot: 'bg-[#C53030]',
      }
    case 'Reserved':
      return {
        badge: 'bg-[#F4F3F9] text-[#4A3F78] border-[#DFDCEF]',
        cardAccent: 'ring-1 ring-[#DFDCEF]',
        dot: 'bg-[#6B5CA5]',
      }
    default:
      return {
        badge: 'bg-[#EEF0F4] text-[#4B5563] border-[#E2E5EB]',
        cardAccent: 'ring-1 ring-[#E5E7EB]',
        dot: 'bg-[#9CA3AF]',
      }
  }
}

export function getPriorityBadge(priority: string): string {
  switch (priority) {
    case 'Emergency':
      return 'bg-[#FDF0F0] text-[#9B2C2C] border-[#F5CECE]'
    case 'Urgent':
      return 'bg-[#FDF3EC] text-[#9C4A1A] border-[#F4D8C4]'
    case 'Standard':
      return 'bg-[#EFF4FA] text-[#1D3557] border-[#D3E0EE]'
    default:
      return 'bg-[#EEF0F4] text-[#4B5563] border-[#E2E5EB]'
  }
}
