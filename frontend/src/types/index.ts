export type UserRole = 'admin' | 'doctor' | 'nurse' | 'housekeeping' | 'reception' | string

export interface AuthUser {
  id: number
  email: string
  full_name: string
  role: UserRole
  role_display_name: string
  permissions: string[]
  hospital_id?: number | null
  department_id?: number | null
  ward_id?: number | null
  is_active: boolean
  last_login_at?: string | null
}

export interface LoginResponse {
  access_token: string
  token_type: string
  expires_in_minutes: number
  user: AuthUser
}

export interface Department {
  id: number
  hospital_id: number
  code: string
  name: string
  floor?: string | null
  avg_cleaning_minutes: number
  is_active: boolean
}

export interface Ward {
  id: number
  department_id: number
  department_name?: string | null
  code: string
  name: string
  ward_type: string
  capacity: number
}

export interface Room {
  id: number
  ward_id: number
  room_number: string
  room_type: string
  is_isolation: boolean
}

export interface Bed {
  id: number
  bed_code: string
  hospital_id: number
  department_id: number
  department_name: string
  ward_id: number
  ward_name: string
  room_id: number
  room_number: string
  bed_category: string
  status: string
  cleaning_status: string
  maintenance_status: string
  last_occupied_at?: string | null
  last_discharge_at?: string | null
  notes?: string | null
  current_patient_id?: number | null
  current_patient_name?: string | null
  current_admission_id?: number | null
  predicted_bed_ready_at?: string | null
  predicted_discharge_at?: string | null
}

export interface ContributingFactor {
  feature: string
  label: string
  impact_hours: number
  direction: string
}

export interface PatientPredictionSummary {
  id: number
  predicted_remaining_stay_hours: number
  predicted_discharge_at: string
  predicted_cleaning_minutes: number
  predicted_bed_ready_at: string
  confidence_lower_at: string
  confidence_upper_at: string
  confidence_score: number
  discharge_model_version: string
  contributing_factors: ContributingFactor[]
  is_demonstration: boolean
}

export interface Patient {
  id: number
  mrn: string
  full_name: string
  age: number
  gender: string
  department_id?: number | null
  department_name?: string | null
  ward_id?: number | null
  ward_name?: string | null
  current_status: string
  admission_type: string
  primary_diagnosis: string
  diagnosis_category: string
  treatment_category: string
  clinical_indicators?: Record<string, unknown> | null
  attending_doctor_id?: number | null
  attending_doctor_name?: string | null
  is_synthetic: boolean
  active_admission_id?: number | null
  assigned_bed_id?: number | null
  assigned_bed_code?: string | null
  admitted_at?: string | null
  expected_discharge_at?: string | null
  actual_discharge_at?: string | null
  latest_prediction?: PatientPredictionSummary | null
  created_at: string
}

export interface PredictionRecord {
  id: number
  admission_id: number
  patient_id: number
  patient_name: string
  mrn: string
  bed_id?: number | null
  bed_code?: string | null
  department_id: number
  department_name: string
  discharge_model_version: string
  cleaning_model_version: string
  predicted_remaining_stay_hours: number
  predicted_discharge_at: string
  predicted_cleaning_minutes: number
  operational_delay_minutes: number
  predicted_bed_ready_at: string
  confidence_lower_at: string
  confidence_upper_at: string
  confidence_score: number
  is_baseline_fallback: boolean
  is_demonstration: boolean
  disclaimer: string
  contributing_factors: ContributingFactor[]
  actual_discharge_at?: string | null
  actual_bed_ready_at?: string | null
  generated_at: string
}

export interface HousekeepingTask {
  id: number
  bed_id: number
  bed_code: string
  department_id: number
  department_name: string
  ward_id: number
  ward_name: string
  bed_category: string
  assigned_to_user_id?: number | null
  assigned_to_name?: string | null
  cleaning_type: string
  status: string
  priority: string
  estimated_duration_minutes: number
  actual_duration_minutes?: number | null
  is_overdue: boolean
  discharge_timestamp?: string | null
  created_at: string
  started_at?: string | null
  completed_at?: string | null
  notes?: string | null
}

export interface DischargeRecord {
  id: number
  admission_id: number
  patient_id: number
  patient_name: string
  mrn: string
  bed_id?: number | null
  bed_code?: string | null
  department_name: string
  status: string
  predicted_discharge_at?: string | null
  approved_at?: string | null
  actual_discharge_at?: string | null
  variance_hours?: number | null
  discharge_summary?: string | null
  initiated_by_name?: string | null
  approved_by_name?: string | null
  created_at: string
}

export interface AdmissionRequest {
  id: number
  patient_id: number
  patient_name: string
  mrn: string
  department_id: number
  department_name: string
  preferred_bed_category: string
  priority: string
  status: string
  estimated_wait_minutes?: number | null
  assigned_bed_id?: number | null
  assigned_bed_code?: string | null
  next_predicted_bed_code?: string | null
  next_predicted_ready_at?: string | null
  notes?: string | null
  requested_at: string
  fulfilled_at?: string | null
}

export interface NotificationItem {
  id: number
  target_role?: string | null
  category: string
  severity: string
  title: string
  message: string
  entity_type?: string | null
  entity_id?: number | null
  is_read: boolean
  created_at: string
}
