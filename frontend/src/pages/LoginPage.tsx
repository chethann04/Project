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
    <div className="flex min-h-screen items-center justify-center bg-[#F7F8FC] p-4">
      <div className="grid w-full max-w-4xl grid-cols-1 gap-6 lg:grid-cols-5">
        <div
          style={{ animationDelay: '0ms' }}
          className="animate-ios-enter flex flex-col justify-between rounded-[28px] bg-gradient-to-b from-[#1E1B4B] to-[#312E81] p-7 text-white shadow-[0_20px_50px_rgba(49,46,129,0.22)] lg:col-span-2"
        >
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/12">
                <Activity className="h-6 w-6 text-[#A5B4FC]" />
              </div>
              <div>
                <h1 className="text-xl font-semibold tracking-tight">BedFlow AI</h1>
                <p className="text-xs text-indigo-200">Patient Bed Turnover Intelligence</p>
              </div>
            </div>
            <p className="mt-6 text-sm leading-relaxed text-indigo-100/90">
              AI-powered hospital capacity planning, discharge readiness tracking, sanitization orchestration, and multi-horizon bed availability forecasting.
            </p>
          </div>

          <div className="mt-8 space-y-2 rounded-2xl border border-white/15 bg-white/[0.07] p-4 text-xs text-indigo-100">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-[#6EE7B7]" />
              Clinical Safety & Synthetic Demo Mode
            </div>
            <p className="leading-relaxed">
              Predictions are operational planning estimates trained on synthetic hospital records. Attending physicians retain sole authority over discharge decisions.
            </p>
          </div>
        </div>

        <Card style={{ animationDelay: '80ms' }} className="rounded-[28px] p-6 sm:p-8 lg:col-span-3">
          <h2 className="text-xl font-semibold tracking-tight text-[#0F172A]">Staff Sign In</h2>
          <p className="mt-1 text-sm text-[#64748B]">
            Access BedFlow AI using your role-authorized credentials.
          </p>

          {serverError && (
            <div className="mt-4 rounded-2xl border border-[#FECDD3] bg-[#FFF1F2] px-4 py-2.5 text-sm text-[#BE123C]">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail className="absolute left-3.5 top-3 h-4 w-4 text-[#94A3B8]" />
                <input
                  type="email"
                  {...register('email')}
                  placeholder="name@bedflow.ai"
                  className="w-full rounded-2xl border border-[#E2E8F0] bg-[#F7F8FC] py-2.5 pl-10 pr-4 text-sm text-[#0F172A] transition-colors focus:border-[#4F46E5] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/15"
                />
              </div>
              {errors.email && <p className="mt-1 text-xs text-[#E11D48]">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="absolute left-3.5 top-3 h-4 w-4 text-[#94A3B8]" />
                <input
                  type="password"
                  {...register('password')}
                  placeholder="Enter password"
                  className="w-full rounded-2xl border border-[#E2E8F0] bg-[#F7F8FC] py-2.5 pl-10 pr-4 text-sm text-[#0F172A] transition-colors focus:border-[#4F46E5] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#4F46E5]/15"
                />
              </div>
              {errors.password && <p className="mt-1 text-xs text-[#E11D48]">{errors.password.message}</p>}
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full py-3">
              {isSubmitting ? 'Signing in...' : 'Sign In to Workspace'}
            </Button>
          </form>

          <div className="mt-6 border-t border-[#E2E8F0] pt-5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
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
                  className="flex items-center justify-between rounded-2xl bg-[#F7F8FC] px-3.5 py-2.5 text-left text-xs transition-all hover:bg-[#EEF2FF] active:scale-[0.98]"
                >
                  <div>
                    <div className="font-semibold text-[#0F172A]">{acc.label}</div>
                    <div className="text-[11px] text-[#64748B]">{acc.email}</div>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-semibold text-[#4F46E5] shadow-xs">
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
