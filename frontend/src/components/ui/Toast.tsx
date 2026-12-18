import React, { createContext, useCallback, useContext, useState } from 'react'
import { CheckCircle2, AlertTriangle, X } from 'lucide-react'

interface ToastMessage {
  id: number
  type: 'success' | 'error'
  text: string
}

interface ToastContextValue {
  showToast: (text: string, type?: 'success' | 'error') => void
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined)

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastMessage[]>([])

  const showToast = useCallback((text: string, type: 'success' | 'error' = 'success') => {
    const id = Date.now() + Math.random()
    setToasts((prev) => [...prev, { id, type, text }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 4500)
  }, [])

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div className="fixed bottom-5 right-5 z-[60] flex max-w-sm flex-col gap-2.5">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="animate-ios-enter flex items-center justify-between gap-3 rounded-2xl border border-black/[0.08] bg-white/95 px-4 py-3 text-sm text-[#111111] shadow-[0_12px_32px_rgba(0,0,0,0.12)] backdrop-blur-xl"
          >
            <div className="flex items-center gap-2.5">
              {t.type === 'success' ? (
                <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#111111] text-white">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                </div>
              ) : (
                <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#FEF2F2] text-[#991B1B]">
                  <AlertTriangle className="h-3.5 w-3.5" />
                </div>
              )}
              <span className="text-xs font-medium">{t.text}</span>
            </div>
            <button
              onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
              className="rounded-full p-1 text-[#71717A] hover:bg-black/5"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used within ToastProvider')
  return ctx
}
