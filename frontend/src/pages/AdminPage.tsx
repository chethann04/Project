import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2, Plus, Shield, Users } from 'lucide-react'
import { apiRequest, ApiError } from '@/services/api'
import { useToast } from '@/components/ui/Toast'
import { Badge, Button, Card, Modal } from '@/components/ui/Primitives'
import { formatDateTime } from '@/utils/formatters'
import type { AuthUser, Department } from '@/types'

export function AdminPage() {
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [tab, setTab] = useState<'users' | 'facility' | 'audit'>('users')
  const [addUserOpen, setAddUserOpen] = useState(false)
  const [addDeptOpen, setAddDeptOpen] = useState(false)

  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('Staff@1234')
  const [roleName, setRoleName] = useState('doctor')

  const [deptCode, setDeptCode] = useState('')
  const [deptName, setDeptName] = useState('')
  const [deptFloor, setDeptFloor] = useState('Floor 7')
  const [avgClean, setAvgClean] = useState(45)

  const { data: users = [] } = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => apiRequest<AuthUser[]>('/users'),
  })

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: () => apiRequest<Department[]>('/departments'),
  })

  const { data: auditLogs = [] } = useQuery({
    queryKey: ['audit-logs'],
    queryFn: () =>
      apiRequest<Array<{ id: number; user_email: string | null; action: string; entity_type: string; entity_id: string | null; created_at: string }>>('/audit-logs?limit=60'),
    enabled: tab === 'audit',
  })

  const createUserMutation = useMutation({
    mutationFn: () =>
      apiRequest('/users', {
        method: 'POST',
        body: JSON.stringify({ email, full_name: fullName, password, role_name: roleName }),
      }),
    onSuccess: () => {
      setAddUserOpen(false)
      setEmail('')
      setFullName('')
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      showToast('Staff user created.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to create user', 'error'),
  })

  const createDeptMutation = useMutation({
    mutationFn: () =>
      apiRequest('/departments', {
        method: 'POST',
        body: JSON.stringify({ code: deptCode, name: deptName, floor: deptFloor, avg_cleaning_minutes: Number(avgClean) }),
      }),
    onSuccess: () => {
      setAddDeptOpen(false)
      setDeptCode('')
      setDeptName('')
      queryClient.invalidateQueries({ queryKey: ['departments'] })
      showToast('Department added.')
    },
    onError: (err) => showToast(err instanceof ApiError ? err.detail : 'Failed to create department', 'error'),
  })

  return (
    <div className="space-y-5">
      <div className="inline-flex flex-wrap rounded-full bg-[#EFF2F9] p-1">
        {[
          { id: 'users', label: 'Staff & RBAC Users', icon: <Users className="h-3.5 w-3.5" /> },
          { id: 'facility', label: 'Departments & Capacity', icon: <Building2 className="h-3.5 w-3.5" /> },
          { id: 'audit', label: 'Security Audit Logs', icon: <Shield className="h-3.5 w-3.5" /> },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as typeof tab)}
            className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
              tab === t.id
                ? 'bg-white text-[#111111] shadow-xs'
                : 'text-[#71717A] hover:text-[#111111]'
            }`}
          >
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {tab === 'users' && (
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold tracking-tight">Hospital Staff Accounts</h3>
            <Button size="sm" onClick={() => setAddUserOpen(true)}>
              <Plus className="h-4 w-4" /> Add Staff Account
            </Button>
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.06] text-[#71717A]">
                  <th className="py-2 pr-3">Name</th>
                  <th className="py-2 pr-3">Email</th>
                  <th className="py-2 pr-3">Role</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Last Login</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-3 pr-3 font-semibold text-[#111111]">{u.full_name}</td>
                    <td className="py-3 pr-3 text-[#52525B]">{u.email}</td>
                    <td className="py-3 pr-3">
                      <Badge className="border-[#E4E4E7] bg-[#F4F4F5] text-[#111111]">{u.role_display_name}</Badge>
                    </td>
                    <td className="py-3 pr-3">{u.is_active ? 'Active' : 'Disabled'}</td>
                    <td className="py-3 tabular-nums text-[#71717A]">{formatDateTime(u.last_login_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === 'facility' && (
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold tracking-tight">Hospital Departments</h3>
            <Button size="sm" onClick={() => setAddDeptOpen(true)}>
              <Plus className="h-4 w-4" /> Add Department
            </Button>
          </div>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {departments.map((d, idx) => (
              <div
                key={d.id}
                style={{ animationDelay: `${idx * 45}ms` }}
                className="animate-ios-enter rounded-2xl bg-[#F5F5F7] p-4 text-xs"
              >
                <div className="flex items-center justify-between font-semibold text-[#111111]">
                  <span>{d.name}</span>
                  <span className="font-mono text-[#111111]">{d.code}</span>
                </div>
                <div className="mt-1 text-[#71717A]">
                  {d.floor || 'Main Building'} - Avg Clean: {d.avg_cleaning_minutes}m
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === 'audit' && (
        <Card className="overflow-x-auto p-5">
          <h3 className="text-sm font-semibold tracking-tight">Recent Security & Operational Audit Trail</h3>
          <table className="mt-3 w-full text-left text-xs">
            <thead>
              <tr className="border-b border-black/[0.06] text-[#71717A]">
                <th className="py-2 pr-3">Timestamp (UTC)</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2">Entity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/[0.05]">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2.5 pr-3 tabular-nums text-[#71717A]">{formatDateTime(l.created_at)}</td>
                  <td className="py-2.5 pr-3">{l.user_email || 'System'}</td>
                  <td className="py-2.5 pr-3 font-mono font-semibold text-[#111111]">{l.action}</td>
                  <td className="py-2.5">
                    {l.entity_type} {l.entity_id ? `#${l.entity_id}` : ''}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Modal open={addUserOpen} onClose={() => setAddUserOpen(false)} title="Create Staff User">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            createUserMutation.mutate()
          }}
          className="space-y-3 text-sm"
        >
          <input
            required
            placeholder="Full Name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <input
            required
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <input
            required
            type="password"
            placeholder="Initial Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <select
            value={roleName}
            onChange={(e) => setRoleName(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          >
            <option value="admin">Hospital Administrator</option>
            <option value="doctor">Physician / Doctor</option>
            <option value="nurse">Nursing Staff</option>
            <option value="housekeeping">Housekeeping Staff</option>
            <option value="reception">Reception / Admission</option>
          </select>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAddUserOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create User</Button>
          </div>
        </form>
      </Modal>

      <Modal open={addDeptOpen} onClose={() => setAddDeptOpen(false)} title="Add Department">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            createDeptMutation.mutate()
          }}
          className="space-y-3 text-sm"
        >
          <input
            required
            placeholder="Code (e.g. NEUR)"
            value={deptCode}
            onChange={(e) => setDeptCode(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <input
            required
            placeholder="Department Name (e.g. Neurology)"
            value={deptName}
            onChange={(e) => setDeptName(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <input
            placeholder="Floor"
            value={deptFloor}
            onChange={(e) => setDeptFloor(e.target.value)}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <input
            type="number"
            min={15}
            max={180}
            value={avgClean}
            onChange={(e) => setAvgClean(Number(e.target.value))}
            className="w-full rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5"
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAddDeptOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Save Department</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
