import { useState } from 'react'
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

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState<string | null>(null)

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
    <div className="flex min-h-screen items-center justify-center bg-[#F5F5F7] p-4">
      <div className="grid w-full max-w-4xl grid-cols-1 gap-6 lg:grid-cols-5">
        <div
          style={{ animationDelay: '0ms' }}
          className="animate-ios-enter flex flex-col justify-between rounded-[28px] bg-gradient-to-br from-[#0F2942] via-[#0B4A6F] to-[#0D9488] p-7 text-white shadow-[0_20px_50px_rgba(0,122,255,0.16)] lg:col-span-2"
        >
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10">
                <Activity className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-semibold tracking-tight">BedFlow AI</h1>
                <p className="text-xs text-zinc-400">Patient Bed Turnover Intelligence</p>
              </div>
            </div>
            <p className="mt-6 text-sm leading-relaxed text-zinc-300">
              AI-powered hospital capacity planning, discharge readiness tracking, sanitization orchestration, and multi-horizon bed availability forecasting.
            </p>
          </div>

          <div className="mt-8 space-y-2 rounded-2xl border border-white/12 bg-white/[0.06] p-4 text-xs text-zinc-300">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-white" />
              Clinical Safety & Synthetic Demo Mode
            </div>
            <p className="leading-relaxed">
              Predictions are operational planning estimates trained on synthetic hospital records. Attending physicians retain sole authority over discharge decisions.
            </p>
          </div>
        </div>

        <Card style={{ animationDelay: '80ms' }} className="rounded-[28px] p-6 sm:p-8 lg:col-span-3">
          <h2 className="text-xl font-semibold tracking-tight text-[#111111]">Staff Sign In</h2>
          <p className="mt-1 text-sm text-[#71717A]">
            Access BedFlow AI using your role-authorized credentials.
          </p>

          {serverError && (
            <div className="mt-4 rounded-2xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-2.5 text-sm text-[#991B1B]">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail className="absolute left-3.5 top-3 h-4 w-4 text-[#A1A1AA]" />
                <input
                  type="email"
                  {...register('email')}
                  placeholder="name@bedflow.ai"
                  className="w-full rounded-2xl border border-black/[0.08] bg-[#F5F5F7] py-2.5 pl-10 pr-4 text-sm text-[#111111] transition-colors focus:border-[#111111] focus:bg-white focus:outline-none focus:ring-2 focus:ring-black/10"
                />
              </div>
              {errors.email && <p className="mt-1 text-xs text-[#DC2626]">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="absolute left-3.5 top-3 h-4 w-4 text-[#A1A1AA]" />
                <input
                  type="password"
                  {...register('password')}
                  placeholder="Enter password"
                  className="w-full rounded-2xl border border-black/[0.08] bg-[#F5F5F7] py-2.5 pl-10 pr-4 text-sm text-[#111111] transition-colors focus:border-[#111111] focus:bg-white focus:outline-none focus:ring-2 focus:ring-black/10"
                />
              </div>
              {errors.password && <p className="mt-1 text-xs text-[#DC2626]">{errors.password.message}</p>}
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full py-3">
              {isSubmitting ? 'Signing in...' : 'Sign In to Workspace'}
            </Button>
          </form>

          <div className="mt-6 border-t border-black/[0.06] pt-5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#71717A]">
              Quick Demo Role Sign-In
            </p>
            <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setValue('email', acc.email)
                    setValue('password', acc.pass)
                  }}
                  className="flex items-center justify-between rounded-2xl bg-[#F5F5F7] px-3.5 py-2.5 text-left text-xs transition-all hover:bg-[#E4E4E7]/70 active:scale-[0.98]"
                >
                  <div>
                    <div className="font-semibold text-[#111111]">{acc.label}</div>
                    <div className="text-[11px] text-[#71717A]">{acc.email}</div>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-semibold text-[#111111] shadow-xs">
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
