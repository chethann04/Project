import { useEffect, useRef, useState } from 'react'
import { Activity, ArrowRight } from 'lucide-react'

export function KineticIntro({
  onComplete,
}: {
  onComplete?: () => void
}) {
  const [visible, setVisible] = useState(true)
  const [fading, setFading] = useState(false)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  const dismiss = () => {
    if (fading) return
    setFading(true)
    window.setTimeout(() => {
      setVisible(false)
      onComplete?.()
    }, 450)
  }

  useEffect(() => {
    if (!visible) return
    const timer = window.setTimeout(() => dismiss(), 2600)
    return () => window.clearTimeout(timer)
  }, [visible])

  useEffect(() => {
    if (!visible) return
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let animId = 0
    let t = 0

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = window.innerWidth * dpr
      canvas.height = window.innerHeight * dpr
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    }
    resize()
    window.addEventListener('resize', resize)

    const waves = [
      { amp: 28, freq: 0.0045, speed: 0.032, yOff: 0.44, color: 'rgba(4, 120, 87, 0.14)', width: 2.2 },
      { amp: 36, freq: 0.0036, speed: 0.024, yOff: 0.5, color: 'rgba(15, 118, 110, 0.12)', width: 1.8 },
      { amp: 22, freq: 0.0052, speed: 0.038, yOff: 0.56, color: 'rgba(180, 83, 9, 0.10)', width: 1.5 },
    ]

    const draw = () => {
      const w = window.innerWidth
      const h = window.innerHeight
      ctx.clearRect(0, 0, w, h)
      t += 1

      for (const wave of waves) {
        ctx.beginPath()
        ctx.lineWidth = wave.width
        ctx.strokeStyle = wave.color
        for (let x = 0; x <= w; x += 8) {
          const y =
            h * wave.yOff +
            Math.sin(x * wave.freq + t * wave.speed) * wave.amp +
            Math.cos(x * wave.freq * 0.6 - t * wave.speed * 0.7) * (wave.amp * 0.45)
          if (x === 0) ctx.moveTo(x, y)
          else ctx.lineTo(x, y)
        }
        ctx.stroke()
      }

      // Subtle kinetic capacity nodes drifting along the center band
      for (let i = 0; i < 9; i++) {
        const px = ((i / 8) * w + t * (1.1 + (i % 3) * 0.35)) % (w + 60) - 30
        const py = h * 0.5 + Math.sin(px * 0.004 + t * 0.03 + i) * 34
        ctx.beginPath()
        ctx.arc(px, py, i % 2 === 0 ? 3.5 : 2.5, 0, Math.PI * 2)
        ctx.fillStyle = i % 3 === 0 ? 'rgba(180, 83, 9, 0.28)' : 'rgba(4, 120, 87, 0.32)'
        ctx.fill()
      }

      animId = window.requestAnimationFrame(draw)
    }
    animId = window.requestAnimationFrame(draw)

    return () => {
      window.cancelAnimationFrame(animId)
      window.removeEventListener('resize', resize)
    }
  }, [visible])

  if (!visible) return null

  return (
    <div
      className={`fixed inset-0 z-[100] flex flex-col items-center justify-center overflow-hidden bg-[#F7F5F0] transition-all duration-500 ${
        fading ? 'pointer-events-none scale-[1.03] opacity-0' : 'opacity-100'
      }`}
    >
      <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />

      <div className="relative z-10 flex flex-col items-center px-6 text-center">
        <div
          style={{ animationDelay: '60ms' }}
          className="animate-ios-modal flex h-16 w-16 items-center justify-center rounded-[22px] bg-gradient-to-br from-[#047857] to-[#0F766E] text-white shadow-[0_16px_40px_rgba(4,120,87,0.28)]"
        >
          <Activity className="h-8 w-8" />
        </div>

        <div className="mt-6 overflow-hidden">
          <h1
            style={{ animationDelay: '180ms' }}
            className="animate-kinetic-word text-3xl font-semibold tracking-tight text-[#1C1917] sm:text-4xl"
          >
            BedFlow AI
          </h1>
        </div>

        <div className="mt-2 overflow-hidden">
          <p
            style={{ animationDelay: '340ms' }}
            className="animate-kinetic-word text-xs font-semibold uppercase tracking-[0.26em] text-[#047857] sm:text-sm"
          >
            Predict &nbsp;•&nbsp; Prepare &nbsp;•&nbsp; Care
          </p>
        </div>

        <div className="mt-7 h-1 w-44 overflow-hidden rounded-full bg-[#E7E2D8]">
          <div className="animate-kinetic-progress h-full rounded-full bg-gradient-to-r from-[#047857] via-[#0F766E] to-[#D97706]" />
        </div>
      </div>

      <button
        type="button"
        onClick={dismiss}
        className="animate-ios-enter absolute bottom-8 right-8 inline-flex items-center gap-1.5 rounded-full border border-[#E7E2D8] bg-white/90 px-4 py-2 text-xs font-semibold text-[#57534E] shadow-xs backdrop-blur-md transition-all hover:bg-white hover:text-[#1C1917] active:scale-95"
      >
        Skip Intro <ArrowRight className="h-3.5 w-3.5" />
      </button>
    </div>
  )
}
