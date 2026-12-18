import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Activity, Lock, Mail, ShieldCheck } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { Button, Card } from '@/components/ui/Primitives'
import { ApiError } from '@/services/api'

const loginSchema = z.object({
  email: z.string().email('Enter a valid staff email address'),
  password: z.string().min(4, 'Password is required'),
})

type LoginFormValues = z.infer<typeof loginSchema>

const DEMO_ACCOUNTS = [
  { label: 'Hospital Admin', email: 'admin@bedflow.ai', pass: 'Admin@1234', badge: 'Full Access' },
  { label: 'Physician / Doctor', email: 'doctor@bedflow.ai', pass: 'Doctor@1234', badge: 'Clinical & Discharge' },
  { label: 'Nursing Staff', email: 'nurse@bedflow.ai', pass: 'Nurse@1234', badge: 'Ward & Progress' },
  { label: 'Housekeeping', email: 'housekeeping@bedflow.ai', pass: 'House@1234', badge: 'Sanitization Queue' },
  { label: 'Reception / Admission', email: 'reception@bedflow.ai', pass: 'Recep@1234', badge: 'Bed Assignment' },
]

const KINETIC_TAGLINES = [
  'Discharge Window Forecasting',
  'Automated Sanitization Queues',
  'Real-Time Ward Capacity',
]

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState<string | null>(null)
  const [taglineIdx, setTaglineIdx] = useState(0)

  useEffect(() => {
    const id = window.setInterval(() => {
      setTaglineIdx((prev) => (prev + 1) % KINETIC_TAGLINES.length)
    }, 2800)
    return () => window.clearInterval(id)
  }, [])

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null)
    try {
      const user = await login(values.email, values.password)
      if (user.role === 'housekeeping') {
        navigate('/housekeeping')
      } else {
        navigate('/')
      }
    } catch (err) {
      setServerError(err instanceof ApiError ? err.detail : 'Unable to sign in. Verify backend is running.')
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F7F5F0] p-4">

      {/* Ambient kinetic background orbs */}
      <div className="animate-kinetic-float pointer-events-none absolute -left-24 -top-24 h-80 w-80 rounded-full bg-[#047857]/[0.08] blur-3xl" />
      <div className="animate-kinetic-float-reverse pointer-events-none absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-[#D97706]/[0.09] blur-3xl" />

      <div className="relative z-10 grid w-full max-w-4xl grid-cols-1 gap-6 lg:grid-cols-5">
        <div
          style={{ animationDelay: '0ms' }}
          className="animate-ios-enter relative flex flex-col justify-between overflow-hidden rounded-[28px] bg-gradient-to-br from-[#064E3B] via-[#047857] to-[#0F766E] p-7 text-white shadow-[0_20px_50px_rgba(4,120,87,0.22)] lg:col-span-2"
        >
          {/* Floating inner glow orbs */}
          <div className="animate-kinetic-float pointer-events-none absolute -right-12 -top-12 h-40 w-40 rounded-full bg-white/10 blur-2xl" />
          <div className="animate-kinetic-float-reverse pointer-events-none absolute -bottom-12 -left-10 h-36 w-36 rounded-full bg-[#FDE68A]/15 blur-2xl" />

          <div className="relative z-10">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 backdrop-blur-xs">
                <Activity className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-semibold tracking-tight">BedFlow AI</h1>
                <p className="text-xs text-emerald-100/80">Patient Bed Turnover Intelligence</p>
              </div>
            </div>

            {/* Animated SVG telemetry waveform */}
            <div className="mt-6 rounded-2xl border border-white/12 bg-black/15 px-3.5 py-3 backdrop-blur-xs">
              <svg viewBox="0 0 240 42" className="h-9 w-full" fill="none">
                <path
                  d="M0 24 L42 24 L54 12 L66 34 L78 6 L92 36 L104 20 L118 24 L158 24 L170 15 L182 30 L194 24 L240 24"
                  stroke="rgba(167, 243, 208, 0.9)"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="animate-kinetic-draw"
                />
              </svg>
              <div className="mt-1 overflow-hidden">
                <div
                  key={taglineIdx}
                  className="animate-kinetic-word text-[11px] font-semibold tracking-wide text-emerald-100"
                >
                  {KINETIC_TAGLINES[taglineIdx]}
                </div>
              </div>
            </div>

            <p className="mt-5 text-sm leading-relaxed text-emerald-50/90">
              AI-powered hospital capacity planning, discharge readiness tracking, sanitization orchestration, and multi-horizon bed availability forecasting.
            </p>
          </div>

          <div className="relative z-10 mt-8 space-y-2 rounded-2xl border border-white/15 bg-white/[0.08] p-4 text-xs text-emerald-50/90 backdrop-blur-xs">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-emerald-200" />
              Clinical Safety & Synthetic Demo Mode
            </div>
            <p className="leading-relaxed">
              Predictions are operational planning estimates trained on synthetic hospital records. Attending physicians retain sole authority over discharge decisions.
            </p>
          </div>
        </div>

        <Card style={{ animationDelay: '90ms' }} className="rounded-[28px] p-6 sm:p-8 lg:col-span-3">
          <div style={{ animationDelay: '150ms' }} className="animate-ios-enter">
            <h2 className="text-xl font-semibold tracking-tight text-[#1C1917]">Staff Sign In</h2>
            <p className="mt-1 text-sm text-[#78716C]">
              Access BedFlow AI using your role-authorized credentials.
            </p>
          </div>

          {serverError && (
            <div className="animate-ios-enter mt-4 rounded-2xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-2.5 text-sm text-[#991B1B]">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
            <div style={{ animationDelay: '210ms' }} className="animate-ios-enter">
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#78716C]">
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail className="absolute left-3.5 top-3 h-4 w-4 text-[#A8A29E]" />
                <input
                  type="email"
                  {...register('email')}
                  placeholder="name@bedflow.ai"
                  className="w-full rounded-2xl border border-[#E7E2D8] bg-[#F7F5F0] py-2.5 pl-10 pr-4 text-sm text-[#1C1917] transition-all focus:border-[#047857] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#047857]/15"
                />
              </div>
              {errors.email && <p className="mt-1 text-xs text-[#DC2626]">{errors.email.message}</p>}
            </div>

            <div style={{ animationDelay: '270ms' }} className="animate-ios-enter">
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#78716C]">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="absolute left-3.5 top-3 h-4 w-4 text-[#A8A29E]" />
                <input
                  type="password"
                  {...register('password')}
                  placeholder="Enter password"
                  className="w-full rounded-2xl border border-[#E7E2D8] bg-[#F7F5F0] py-2.5 pl-10 pr-4 text-sm text-[#1C1917] transition-all focus:border-[#047857] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#047857]/15"
                />
              </div>
              {errors.password && <p className="mt-1 text-xs text-[#DC2626]">{errors.password.message}</p>}
            </div>

            <div style={{ animationDelay: '330ms' }} className="animate-ios-enter">
              <Button type="submit" disabled={isSubmitting} className="w-full py-3">
                {isSubmitting ? 'Signing in...' : 'Sign In to Workspace'}
              </Button>
            </div>
          </form>

          <div style={{ animationDelay: '390ms' }} className="animate-ios-enter mt-6 border-t border-[#E7E2D8] pt-5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#78716C]">
              Quick Demo Role Sign-In
            </p>
            <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map((acc, idx) => (
                <button
                  key={acc.email}
                  type="button"
                  style={{ animationDelay: `${420 + idx * 45}ms` }}
                  onClick={() => {
                    setValue('email', acc.email)
                    setValue('password', acc.pass)
                  }}
                  className="animate-ios-enter flex items-center justify-between rounded-2xl border border-[#E7E2D8]/80 bg-[#F7F5F0] px-3.5 py-2.5 text-left text-xs transition-all hover:-translate-y-0.5 hover:border-[#047857]/30 hover:bg-[#ECFDF5]/60 active:scale-[0.98]"
                >
                  <div>
                    <div className="font-semibold text-[#1C1917]">{acc.label}</div>
                    <div className="text-[11px] text-[#78716C]">{acc.email}</div>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-semibold text-[#047857] shadow-xs">
                    {acc.badge}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </Card>
      </div>
    </div>
  )
}
