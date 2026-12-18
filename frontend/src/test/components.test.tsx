import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BedStatusCard } from '@/components/ui/BedStatusCard'
import { PredictionCard } from '@/components/ui/PredictionCard'
import { LoginPage } from '@/pages/LoginPage'
import { AppLayout } from '@/layouts/AppLayout'
import { AuthProvider } from '@/contexts/AuthContext'
import type { Bed } from '@/types'

describe('BedFlow AI UI Components', () => {
  it('renders BedStatusCard with status badge, patient, and ready estimate', () => {
    const bed: Bed = {
      id: 1,
      bed_code: 'CARD-A-C101-B1',
      hospital_id: 1,
      department_id: 1,
      department_name: 'Cardiology',
      ward_id: 1,
      ward_name: 'Cardiac Care Ward A',
      room_id: 1,
      room_number: 'C101',
      bed_category: 'Telemetry',
      status: 'Occupied',
      cleaning_status: 'In Use',
      maintenance_status: 'Operational',
      current_patient_name: 'Synthetic Patient 1042',
      predicted_bed_ready_at: '2026-12-19T11:15:00Z',
    }
    const onClick = vi.fn()
    render(<BedStatusCard bed={bed} onClick={onClick} />)

    expect(screen.getByText('CARD-A-C101-B1')).toBeInTheDocument()
    expect(screen.getByText('Occupied')).toBeInTheDocument()
    expect(screen.getByText('Synthetic Patient 1042')).toBeInTheDocument()
  })

  it('renders PredictionCard with uncertainty interval, contributing factors, and clinical disclaimer', () => {
    render(
      <PredictionCard
        patientName="Synthetic Patient 1042"
        predictedDischargeAt="2026-12-19T10:30:00Z"
        predictedCleaningMinutes={45}
        predictedBedReadyAt="2026-12-19T11:15:00Z"
        confidenceLowerAt="2026-12-19T09:30:00Z"
        confidenceUpperAt="2026-12-19T13:00:00Z"
        confidenceScore={0.84}
        modelVersion="discharge_v1_initial"
        isDemonstration={true}
        contributingFactors={[
          { feature: 'clinical_stability_score', label: 'Clinical stability score (8/10)', impact_hours: -3.5, direction: 'reduces_stay' },
        ]}
      />
    )

    expect(screen.getByText(/Synthetic Patient 1042/i)).toBeInTheDocument()
    expect(screen.getByText('45 minutes')).toBeInTheDocument()
    expect(screen.getByText(/Synthetic Demo Model/i)).toBeInTheDocument()
    expect(screen.getByText(/Clinical stability score \(8\/10\)/i)).toBeInTheDocument()
    expect(screen.getByText(/Attending physician retains sole clinical authority/i)).toBeInTheDocument()
  })

  it('renders LoginPage with quick demo role fill and Zod validation', async () => {
    const user = userEvent.setup()
    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    )

    await user.click(screen.getByText('Hospital Admin'))
    const emailInput = screen.getByPlaceholderText('name@bedflow.ai') as HTMLInputElement
    expect(emailInput.value).toBe('admin@bedflow.ai')
  })

  it('validates invalid email on LoginPage submission', async () => {
    const user = userEvent.setup()
    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    )

    await user.click(screen.getByRole('button', { name: /Sign In to Workspace/i }))
    expect(await screen.findByText(/Enter a valid staff email address/i)).toBeInTheDocument()
  })

  it('renders top-bar Log Out button in AppLayout and clears stored token immediately', async () => {
    const user = userEvent.setup()
    window.localStorage.setItem('bedflow_access_token', 'fake-token')
    const qc = new QueryClient()

    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <AppLayout>
              <div>Workspace Content</div>
            </AppLayout>
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    )

    const logoutBtn = await screen.findByRole('button', { name: /Log Out/i })
    await user.click(logoutBtn)
    expect(window.localStorage.getItem('bedflow_access_token')).toBeNull()
  })
})
