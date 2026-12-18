import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Activity,
  BarChart3,
  BedDouble,
  Bell,
  BrainCircuit,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Droplets,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  UserPlus,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { apiRequest } from '@/services/api'
import { Badge, Button } from '@/components/ui/Primitives'
import { cn, formatDateTime } from '@/utils/formatters'
import type { NotificationItem } from '@/types'

interface NavItem {
  path: string
  label: string
  icon: React.ReactNode
  permission?: string
}

const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Dashboard', icon: <LayoutDashboard className="h-4 w-4" />, permission: 'dashboard:view' },
  { path: '/beds', label: 'Bed Management', icon: <BedDouble className="h-4 w-4" />, permission: 'beds:view' },
  { path: '/patients', label: 'Patients', icon: <Users className="h-4 w-4" />, permission: 'patients:view' },
  { path: '/predictions', label: 'AI Predictions', icon: <BrainCircuit className="h-4 w-4" />, permission: 'predictions:view' },
  { path: '/discharges', label: 'Discharges', icon: <ClipboardCheck className="h-4 w-4" />, permission: 'patients:view' },
  { path: '/housekeeping', label: 'Housekeeping', icon: <Droplets className="h-4 w-4" />, permission: 'housekeeping:view' },
  { path: '/admissions', label: 'Admissions Queue', icon: <UserPlus className="h-4 w-4" />, permission: 'admissions:view' },
  { path: '/analytics', label: 'Analytics & Reports', icon: <BarChart3 className="h-4 w-4" />, permission: 'analytics:view' },
  { path: '/admin', label: 'Administration', icon: <Settings className="h-4 w-4" />, permission: 'users:manage' },
]

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, logout, hasPermission } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [collapsed, setCollapsed] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)

  const visibleNav = NAV_ITEMS.filter((item) => !item.permission || hasPermission(item.permission))
  const currentNav = visibleNav.find((n) => n.path === location.pathname) || visibleNav[0]

  const { data: notifications = [] } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => apiRequest<NotificationItem[]>('/notifications'),
    refetchInterval: 30000,
    enabled: Boolean(user),
  })

  const unreadCount = notifications.filter((n) => !n.is_read).length

  const markReadMutation = useMutation({
    mutationFn: (id: number) => apiRequest(`/notifications/${id}/read`, { method: 'POST' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  })

  const markAllMutation = useMutation({
    mutationFn: () => apiRequest('/notifications/read-all', { method: 'POST' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  })

  const handleLogout = async () => {
    setProfileOpen(false)
    setMobileMenuOpen(false)
    queryClient.clear()
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex min-h-screen bg-[#F7F8FC] text-[#0F172A]">
      <aside
        className={cn(
          'hidden border-r border-[#E2E8F0]/80 bg-white/90 backdrop-blur-xl transition-all duration-200 lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col',
          collapsed ? 'w-[74px]' : 'w-64'
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#E2E8F0]/70 px-4">
          <Link to="/" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-[#4F46E5] text-white shadow-[0_3px_10px_rgba(79,70,229,0.28)]">
              <Activity className="h-5 w-5" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-[15px] font-semibold tracking-tight text-[#0F172A]">
                  BedFlow AI
                </div>
                <div className="text-[10px] font-semibold uppercase tracking-wider text-[#0891B2]">
                  Turnover OS
                </div>
              </div>
            )}
          </Link>
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="flex h-7 w-7 items-center justify-center rounded-full bg-[#F1F5F9] text-[#64748B] transition-colors hover:bg-[#E2E8F0]"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {visibleNav.map((item) => {
            const active = location.pathname === item.path
            return (
              <Link
                key={item.path}
                to={item.path}
                title={collapsed ? item.label : undefined}
                className={cn(
                  'flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-[13px] transition-all duration-150 active:scale-[0.98]',
                  active
                    ? 'bg-[#EEF2FF] font-semibold text-[#4F46E5]'
                    : 'font-medium text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]'
                )}
              >
                <span className={active ? 'text-[#4F46E5]' : 'text-[#94A3B8]'}>{item.icon}</span>
                {!collapsed && <span className="truncate">{item.label}</span>}
              </Link>
            )
          })}
        </nav>

        <div className="border-t border-[#E2E8F0]/70 p-3">
          {!collapsed && user && (
            <div className="mb-2.5 rounded-2xl bg-[#F7F8FC] p-3">
              <div className="truncate text-xs font-semibold text-[#0F172A]">
                {user.full_name}
              </div>
              <div className="mt-0.5 truncate text-[11px] font-medium text-[#0891B2]">
                {user.role_display_name}
              </div>
            </div>
          )}
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-2xl px-3.5 py-2 text-[13px] font-medium text-[#64748B] transition-colors hover:bg-[#FFF1F2] hover:text-[#BE123C]"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="animate-ios-backdrop fixed inset-0 bg-[#0F172A]/20 backdrop-blur-xs" onClick={() => setMobileMenuOpen(false)} />
          <div className="animate-ios-sheet relative z-10 flex w-72 flex-col rounded-r-[28px] bg-white/95 p-4 shadow-2xl backdrop-blur-xl">
            <div className="flex items-center justify-between border-b border-[#E2E8F0]/80 pb-3">
              <div className="flex items-center gap-2 font-semibold text-[#0F172A]">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#4F46E5] text-white">
                  <Activity className="h-4 w-4" />
                </div>
                BedFlow AI
              </div>
              <button
                onClick={() => setMobileMenuOpen(false)}
                className="flex h-7 w-7 items-center justify-center rounded-full bg-[#F1F5F9] text-[#64748B]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <nav className="mt-4 flex-1 space-y-1">
              {visibleNav.map((item) => {
                const active = location.pathname === item.path
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    onClick={() => setMobileMenuOpen(false)}
                    className={cn(
                      'flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-sm font-medium',
                      active ? 'bg-[#EEF2FF] font-semibold text-[#4F46E5]' : 'text-[#475569]'
                    )}
                  >
                    {item.icon}
                    <span>{item.label}</span>
                  </Link>
                )
              })}
            </nav>
            <Button variant="outline" onClick={handleLogout} className="mt-4 w-full">
              <LogOut className="h-4 w-4" /> Sign Out
            </Button>
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#E2E8F0]/80 bg-[#F7F8FC]/85 px-4 backdrop-blur-xl lg:px-7">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="flex h-9 w-9 items-center justify-center rounded-full bg-white text-[#0F172A] shadow-xs lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-[#64748B]">
                <span>BedFlow AI</span>
                <span>/</span>
                <span className="text-[#4F46E5]">{currentNav?.label || 'Workspace'}</span>
              </div>
              <h1 className="text-lg font-semibold tracking-tight text-[#0F172A] sm:text-xl">
                {currentNav?.label || 'Hospital Operations'}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <Badge className="hidden border-[#E2E8F0] bg-white text-[#475569] sm:inline-flex">
              Synthetic Demo Mode
            </Badge>

            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen((o) => !o)
                  setProfileOpen(false)
                }}
                className="relative flex h-9 w-9 items-center justify-center rounded-full border border-[#E2E8F0] bg-white text-[#0F172A] shadow-[0_1px_3px_rgba(15,23,42,0.04)] transition-transform active:scale-95"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#E11D48] px-1 text-[10px] font-semibold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="animate-ios-popover absolute right-0 mt-2 w-80 rounded-[24px] border border-[#E2E8F0] bg-white/95 p-3.5 shadow-[0_16px_44px_rgba(15,23,42,0.14)] backdrop-blur-xl sm:w-96">
                  <div className="flex items-center justify-between border-b border-[#E2E8F0]/80 pb-2.5">
                    <span className="text-sm font-semibold text-[#0F172A]">Operational Alerts</span>
                    {unreadCount > 0 && (
                      <button
                        onClick={() => markAllMutation.mutate()}
                        className="text-xs font-semibold text-[#4F46E5] hover:opacity-80"
                      >
                        Mark all read
                      </button>
                    )}
                  </div>
                  <div className="mt-2.5 max-h-80 space-y-2 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <p className="py-6 text-center text-xs text-[#64748B]">No alerts at this time.</p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          onClick={() => !n.is_read && markReadMutation.mutate(n.id)}
                          className={cn(
                            'cursor-pointer rounded-2xl p-3 text-xs transition-colors',
                            n.is_read
                              ? 'bg-[#F7F8FC] text-[#64748B]'
                              : 'bg-[#EEF2FF] text-[#0F172A] ring-1 ring-[#C7D2FE]'
                          )}
                        >
                          <div className="flex items-center justify-between gap-2 font-semibold">
                            <span>{n.title}</span>
                            <span className="text-[10px] font-normal text-[#64748B]">
                              {formatDateTime(n.created_at)}
                            </span>
                          </div>
                          <p className="mt-1 text-[11px] leading-relaxed text-[#475569]">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {user && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setProfileOpen((p) => !p)
                    setNotifOpen(false)
                  }}
                  className="hidden items-center gap-2 rounded-full border border-[#E2E8F0] bg-white px-3.5 py-1.5 text-xs shadow-[0_1px_3px_rgba(15,23,42,0.03)] transition-colors hover:bg-[#F8FAFC] md:flex"
                >
                  <div className="h-2 w-2 rounded-full bg-[#10B981]" />
                  <span className="font-semibold text-[#0F172A]">{user.full_name}</span>
                  <span className="rounded-full bg-[#EEF2FF] px-2 py-0.5 text-[10px] font-semibold uppercase text-[#4F46E5]">
                    {user.role}
                  </span>
                </button>

                {profileOpen && (
                  <div className="animate-ios-popover absolute right-0 mt-2 w-60 rounded-[22px] border border-[#E2E8F0] bg-white/95 p-3 shadow-[0_16px_44px_rgba(15,23,42,0.14)] backdrop-blur-xl">
                    <div className="border-b border-[#E2E8F0]/80 pb-2.5">
                      <div className="truncate text-xs font-semibold text-[#0F172A]">{user.full_name}</div>
                      <div className="truncate text-[11px] text-[#64748B]">{user.email}</div>
                      <div className="mt-1 text-[10px] font-semibold uppercase text-[#0891B2]">
                        {user.role_display_name}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="mt-2 flex w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#BE123C] transition-colors hover:bg-[#FFF1F2]"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Log Out
                    </button>
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-semibold text-[#BE123C] shadow-[0_1px_3px_rgba(15,23,42,0.03)] transition-all hover:bg-[#FFF1F2] active:scale-95"
              aria-label="Log Out"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Log Out</span>
            </button>
          </div>
        </header>

        <main key={location.pathname} className="animate-ios-enter flex-1 p-4 lg:p-6">
          {children}
        </main>
      </div>
    </div>
  )
}
