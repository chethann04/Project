import React from 'react'
import { AlertCircle, Inbox, X } from 'lucide-react'
import { cn } from '@/utils/formatters'

export function Card({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={cn(
        'rounded-[22px] border border-black/[0.05] bg-white shadow-[0_1px_2px_rgba(16,24,40,0.03),0_8px_24px_rgba(16,24,40,0.03)]',
        className
      )}
    >
      {children}
    </div>
  )
}

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
}) {
  const variants = {
    primary: 'bg-[#1D3557] text-white shadow-[0_2px_8px_rgba(29,53,87,0.18)] hover:bg-[#152842] disabled:bg-[#1D3557]/40',
    secondary: 'bg-[#2A6F68] text-white shadow-[0_2px_8px_rgba(42,111,104,0.16)] hover:bg-[#215A54] disabled:bg-[#2A6F68]/40',
    outline: 'border border-black/[0.08] bg-white text-[#111827] shadow-[0_1px_2px_rgba(0,0,0,0.03)] hover:bg-[#F5F6F8]',
    danger: 'bg-[#B42318] text-white shadow-[0_2px_8px_rgba(180,35,24,0.16)] hover:bg-[#912018] disabled:bg-[#B42318]/40',
    ghost: 'text-[#4B5563] hover:bg-black/[0.04]',
  }
  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
    lg: 'px-6 py-2.5 text-sm',
  }
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-1.5 rounded-full font-medium transition-all duration-150 active:scale-[0.98] focus:outline-none focus:ring-2 focus:ring-[#1D3557]/25 disabled:cursor-not-allowed',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  )
}

export function Badge({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-tight',
        className
      )}
    >
      {children}
    </span>
  )
}

export function KpiCard({
  title,
  value,
  subtitle,
  icon,
  accentClass = 'text-[#1D3557] bg-[#EFF4FA]',
}: {
  title: string
  value: string | number
  subtitle?: string
  icon: React.ReactNode
  accentClass?: string
}) {
  return (
    <Card className="p-4.5 transition-all duration-200 hover:shadow-[0_4px_16px_rgba(16,24,40,0.06)]">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">
            {title}
          </p>
          <p className="mt-1.5 text-[28px] font-semibold leading-tight tracking-tight tabular-nums text-[#111827]">
            {value}
          </p>
          {subtitle && (
            <p className="mt-1 text-xs text-[#6B7280]">{subtitle}</p>
          )}
        </div>
        <div className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl', accentClass)}>
          {icon}
        </div>
      </div>
    </Card>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-[22px] bg-[#E5E7EB]', className)} />
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[22px] border border-dashed border-black/10 bg-white/75 p-10 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F5F6F8] text-[#6B7280]">
        <Inbox className="h-6 w-6" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#111827]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[#6B7280]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-[20px] border border-[#F5CECE] bg-[#FDF0F0] px-4 py-3 text-sm text-[#9B2C2C]">
      <div className="flex items-center gap-2">
        <AlertCircle className="h-4 w-4 shrink-0" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  )
}

export function Modal({
  open,
  onClose,
  title,
  children,
  maxWidth = 'max-w-lg',
}: {
  open: boolean
  onClose: () => void
  title: string
  children: React.ReactNode
  maxWidth?: string
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 p-4 backdrop-blur-md">
      <div
        className={cn(
          'w-full overflow-hidden rounded-[28px] border border-black/[0.06] bg-white shadow-[0_24px_60px_rgba(16,24,40,0.16)]',
          maxWidth
        )}
      >
        <div className="flex items-center justify-between border-b border-black/[0.05] bg-[#FAFAFB] px-6 py-4">
          <h3 className="text-base font-semibold tracking-tight text-[#111827]">{title}</h3>
          <button
            onClick={onClose}
            className="flex h-7 w-7 items-center justify-center rounded-full bg-[#EEF0F4] text-[#6B7280] transition-colors hover:bg-[#E2E5EB]"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[82vh] overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  )
}

export function SlideOverPanel({
  open,
  onClose,
  title,
  subtitle,
  children,
}: {
  open: boolean
  onClose: () => void
  title: string
  subtitle?: string
  children: React.ReactNode
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/20 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-xl flex-col rounded-l-[28px] border-l border-black/[0.06] bg-[#F5F6F8] shadow-[-16px_0_48px_rgba(16,24,40,0.12)]">
        <div className="flex items-start justify-between rounded-tl-[28px] border-b border-black/[0.05] bg-white/95 px-6 py-4 backdrop-blur-xl">
          <div>
            <h3 className="text-base font-semibold tracking-tight text-[#111827]">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-[#6B7280]">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="flex h-7 w-7 items-center justify-center rounded-full bg-[#EEF0F4] text-[#6B7280] transition-colors hover:bg-[#E2E5EB]"
            aria-label="Close panel"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  )
}
