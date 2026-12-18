# BedFlow AI REST API Documentation

Base URL: `/api` (OpenAPI interactive UI available at `/api/docs`).

All protected endpoints require `Authorization: Bearer <jwt_token>`.

## Authentication & Users
- `POST /api/auth/login` — Authenticate staff email + Argon2id password, returns JWT & role permissions.
- `POST /api/auth/logout` — Records logout audit event.
- `GET /api/auth/me` — Returns current authenticated staff profile and permission codes.
- `GET /api/users`, `POST /api/users`, `PUT /api/users/{id}`, `GET /api/roles` — Admin staff & RBAC management.

## Dashboard & Forecasting
- `GET /api/dashboard/overview?department_id=` — KPI cards, department occupancy, 24h availability projection, weekly turnover trends, predicted discharge timeline, upcoming admissions, beds needing attention, high-demand alerts.
- `GET /api/dashboard/occupancy` — Department occupancy snapshot.
- `GET /api/dashboard/forecast?department_id=&ward_id=&bed_category=` — Multi-horizon bed availability forecast (6h, 12h, 24h, 48h, 7d).

## Facility & Bed Management
- `GET /api/hospitals`, `PUT /api/hospitals/{id}/settings`
- `GET /api/departments`, `POST /api/departments`
- `GET /api/wards`, `POST /api/wards`
- `GET /api/rooms`, `POST /api/rooms`
- `GET /api/beds`, `POST /api/beds`, `GET /api/beds/availability`, `GET /api/beds/{id}`, `PUT /api/beds/{id}`
- `POST /api/beds/{id}/status` — Enforces backend transition guards (blocks bypassing cleaning or clearing occupied beds).
- `GET /api/beds/{id}/history` — Immutable bed status transition audit trail.
- `GET /api/maintenance`, `POST /api/maintenance`, `POST /api/maintenance/{id}/resolve`

## Patients & Clinical Progress
- `GET /api/patients?search=&department_id=&status=&page=&page_size=`
- `POST /api/patients` — Registers synthetic patient, creates admission, optionally assigns bed, generates initial ML prediction.
- `GET /api/patients/{id}`, `PUT /api/patients/{id}`
- `GET /api/patients/{id}/progress`, `POST /api/patients/{id}/progress` — Records clinical progress and triggers prediction recalculation.
- `GET /api/patients/{id}/assessments`, `POST /api/patients/{id}/assessments` — Records discharge readiness and updates bed/prediction state.
- `GET /api/patients/{id}/history`

## Admissions & Waiting List
- `GET /api/admissions`, `POST /api/admissions`
- `POST /api/admissions/{id}/assign-bed` — Transactional assignment enforcing one active patient per bed.
- `POST /api/admissions/{id}/transfer-bed` — Releases prior bed to `Awaiting Cleaning`, assigns target bed.
- `GET /api/admissions/requests`, `POST /api/admissions/requests`, `POST /api/admissions/requests/{id}/assign-bed`, `POST /api/admissions/requests/{id}/cancel`

## Discharges & Housekeeping
- `GET /api/discharges`, `POST /api/discharges`, `POST /api/discharges/{id}/approve`, `POST /api/discharges/{id}/complete`
- `GET /api/housekeeping/tasks`, `POST /api/housekeeping/tasks/{id}/start`, `POST /api/housekeeping/tasks/{id}/complete`, `POST /api/housekeeping/tasks/{id}/report-issue`

## Machine Learning Predictions & Governance
- `POST /api/predictions/predict` — Generates calibrated discharge + cleaning + bed-ready prediction with uncertainty bounds & contributing factors.
- `GET /api/predictions`, `GET /api/predictions/{id}`, `GET /api/predictions/forecast`, `GET /api/predictions/models`
- `POST /api/predictions/upload-dataset?dataset_type=admissions|cleaning` — Admin CSV upload.
- `POST /api/predictions/retrain` — Admin model suite training & chronological validation.

## Analytics, Reporting, Notifications & Audit
- `GET /api/analytics/occupancy`, `GET /api/analytics/turnover`, `GET /api/analytics/prediction-performance`
- `GET /api/analytics/export?format=csv|pdf` — Streams downloadable CSV or ReportLab PDF reports.
- `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`
- `GET /api/audit-logs`
