import React from 'react'
import { AlertCircle, Inbox, X } from 'lucide-react'
import { cn } from '@/utils/formatters'

export function Card({
  children,
  className,
  style,
}: {
  children: React.ReactNode
  className?: string
  style?: React.CSSProperties
}) {
  return (
    <div
      style={style}
      className={cn(
        'animate-ios-enter rounded-[22px] border border-black/[0.06] bg-white shadow-[0_1px_2px_rgba(0,0,0,0.03),0_8px_24px_rgba(0,0,0,0.03)]',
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
    primary: 'bg-[#007AFF] text-white shadow-[0_2px_8px_rgba(0,122,255,0.22)] hover:bg-[#0066D6] disabled:bg-[#007AFF]/40',
    secondary: 'bg-[#0D9488] text-white shadow-[0_2px_8px_rgba(13,148,136,0.2)] hover:bg-[#0F766E] disabled:bg-[#0D9488]/40',
    outline: 'border border-black/[0.1] bg-white text-[#111111] shadow-[0_1px_2px_rgba(0,0,0,0.03)] hover:bg-[#F4F4F5]',
    danger: 'bg-[#DC2626] text-white shadow-[0_2px_8px_rgba(220,38,38,0.16)] hover:bg-[#B91C1C] disabled:bg-[#DC2626]/35',
    ghost: 'text-[#52525B] hover:bg-black/[0.05]',
  }
  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
    lg: 'px-6 py-2.5 text-sm',
  }
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-1.5 rounded-full font-medium transition-all duration-150 active:scale-[0.97] focus:outline-none focus:ring-2 focus:ring-black/20 disabled:cursor-not-allowed',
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
  accentClass = 'text-[#007AFF] bg-[#EFF6FF]',
  delayMs = 0,
}: {
  title: string
  value: string | number
  subtitle?: string
  icon: React.ReactNode
  accentClass?: string
  delayMs?: number
}) {
  return (
    <Card
      style={{ animationDelay: `${delayMs}ms` }}
      className="p-4.5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-[0_10px_28px_rgba(0,0,0,0.06)]"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">
            {title}
          </p>
          <p className="mt-1.5 text-[28px] font-semibold leading-tight tracking-tight tabular-nums text-[#111111]">
            {value}
          </p>
          {subtitle && (
            <p className="mt-1 text-xs text-[#71717A]">{subtitle}</p>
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
  return <div className={cn('animate-pulse rounded-[22px] bg-[#E4E4E7]', className)} />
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
    <div className="animate-ios-enter flex flex-col items-center justify-center rounded-[22px] border border-dashed border-black/12 bg-white/80 p-10 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F4F4F5] text-[#111111]">
        <Inbox className="h-6 w-6" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#111111]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[#71717A]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="animate-ios-enter flex items-center justify-between gap-3 rounded-[20px] border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#991B1B]">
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
    <div className="animate-ios-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/25 p-4 backdrop-blur-md">
      <div
        className={cn(
          'animate-ios-modal w-full overflow-hidden rounded-[28px] border border-black/[0.08] bg-white shadow-[0_24px_60px_rgba(0,0,0,0.16)]',
          maxWidth
        )}
      >
        <div className="flex items-center justify-between border-b border-black/[0.06] bg-[#FAFAFA] px-6 py-4">
          <h3 className="text-base font-semibold tracking-tight text-[#111111]">{title}</h3>
          <button
            onClick={onClose}
            className="flex h-7 w-7 items-center justify-center rounded-full bg-[#F4F4F5] text-[#52525B] transition-colors hover:bg-[#E4E4E7]"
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
    <div className="animate-ios-backdrop fixed inset-0 z-50 flex justify-end bg-black/20 backdrop-blur-sm">
      <div className="animate-ios-sheet flex h-full w-full max-w-xl flex-col rounded-l-[28px] border-l border-black/[0.08] bg-[#F5F5F7] shadow-[-16px_0_48px_rgba(0,0,0,0.14)]">
        <div className="flex items-start justify-between rounded-tl-[28px] border-b border-black/[0.06] bg-white/95 px-6 py-4 backdrop-blur-xl">
          <div>
            <h3 className="text-base font-semibold tracking-tight text-[#111111]">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-[#71717A]">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="flex h-7 w-7 items-center justify-center rounded-full bg-[#F4F4F5] text-[#52525B] transition-colors hover:bg-[#E4E4E7]"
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
