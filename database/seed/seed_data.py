"""Database seeding script for BedFlow AI.

Creates roles, permissions, demo staff accounts, hospital structure (departments,
wards, rooms, beds), realistic synthetic patients, historical discharged records,
housekeeping tasks, maintenance records, admission waiting list, notifications,
and registers trained ML model versions + initial predictions.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import joblib  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    Admission,
    AdmissionRequest,
    AuditLog,
    Bed,
    BedAssignment,
    BedStatusHistory,
    Department,
    DischargeAssessment,
    DischargeRecord,
    Hospital,
    HousekeepingTask,
    MaintenanceRecord,
    Notification,
    Patient,
    PatientProgress,
    Permission,
    PredictionModelVersion,
    PredictionRecord,
    Role,
    Room,
    User,
    Ward,
)
from ml.prediction.predictor import BedTurnoverPredictor  # noqa: E402


ROLE_PERMISSIONS = {
    "admin": [
        "dashboard:view",
        "beds:view",
        "beds:manage",
        "beds:assign",
        "beds:status_change",
        "patients:view",
        "patients:manage",
        "patients:progress",
        "admissions:view",
        "admissions:manage",
        "discharge:assess",
        "discharge:approve",
        "housekeeping:view",
        "housekeeping:manage",
        "predictions:view",
        "predictions:run",
        "analytics:view",
        "ml:manage",
        "users:manage",
        "audit:view",
    ],
    "doctor": [
        "dashboard:view",
        "beds:view",
        "patients:view",
        "patients:manage",
        "patients:progress",
        "admissions:view",
        "discharge:assess",
        "discharge:approve",
        "predictions:view",
        "predictions:run",
        "analytics:view",
    ],
    "nurse": [
        "dashboard:view",
        "beds:view",
        "beds:status_change",
        "patients:view",
        "patients:progress",
        "admissions:view",
        "discharge:assess",
        "predictions:view",
        "housekeeping:view",
    ],
    "housekeeping": [
        "dashboard:view",
        "beds:view",
        "beds:status_change",
        "housekeeping:view",
        "housekeeping:manage",
    ],
    "reception": [
        "dashboard:view",
        "beds:view",
        "beds:assign",
        "patients:view",
        "patients:manage",
        "admissions:view",
        "admissions:manage",
        "predictions:view",
    ],
}

ROLE_META = {
    "admin": ("Hospital Administrator", "Full hospital capacity, staff, analytics, and ML model governance"),
    "doctor": ("Physician / Doctor", "Clinical progress, discharge readiness assessment, and discharge approval"),
    "nurse": ("Nursing Staff", "Ward bed monitoring, patient status updates, and care coordination"),
    "housekeeping": ("Housekeeping Staff", "Bed sanitization queue, cleaning lifecycle, and maintenance reporting"),
    "reception": ("Reception / Admission", "Admission requests, bed availability lookup, and authorized bed assignment"),
}


def seed_database() -> dict:
    settings = get_settings()
    rng = random.Random(42)
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        existing_admin = db.execute(select(User).where(User.email == "admin@bedflow.ai")).scalar_one_or_none()
        if existing_admin is not None:
            return {"status": "already_seeded"}

        # 1. Permissions & Roles
        perm_map: dict[str, Permission] = {}
        all_codes = sorted({code for codes in ROLE_PERMISSIONS.values() for code in codes})
        for code in all_codes:
            perm = Permission(code=code, description=f"Permission for {code}")
            db.add(perm)
            perm_map[code] = perm
        db.flush()

        role_map: dict[str, Role] = {}
        for r_name, codes in ROLE_PERMISSIONS.items():
            disp, desc = ROLE_META[r_name]
            role = Role(
                name=r_name,
                display_name=disp,
                description=desc,
                permissions=[perm_map[c] for c in codes],
            )
            db.add(role)
            role_map[r_name] = role
        db.flush()

        # 2. Hospital
        hospital = Hospital(
            code="BCMC",
            name="BedFlow Central Medical Center",
            timezone="UTC",
            address="450 Healthcare Innovation Pkwy, Metro District",
            total_licensed_beds=60,
            high_occupancy_threshold_pct=85.0,
        )
        db.add(hospital)
        db.flush()

        # 3. Departments, Wards, Rooms, Beds
        dept_specs = [
            ("CARD", "Cardiology", "Floor 3", 45, "Telemetry", [("CARD-A", "Cardiac Care Ward A", "Telemetry"), ("CARD-B", "Cardiac Step-Down Ward B", "General")]),
            ("ORTH", "Orthopedics", "Floor 4", 50, "Standard", [("ORTH-A", "Orthopedic Surgery Ward", "Surgical"), ("ORTH-B", "Ortho Rehab Ward", "Rehab")]),
            ("GMED", "General Medicine", "Floor 2", 40, "Standard", [("GMED-A", "General Medical East", "General"), ("GMED-B", "General Medical West", "General")]),
            ("ICU", "ICU", "Floor 5", 75, "ICU", [("ICU-A", "Medical Intensive Care", "ICU"), ("ICU-B", "Surgical Intensive Care", "ICU")]),
            ("EMER", "Emergency", "Floor 1", 35, "Standard", [("EMER-A", "Emergency Observation Bay", "Observation"), ("EMER-B", "Acute Stabilization Bay", "Acute")]),
            ("PEDS", "Pediatrics", "Floor 6", 42, "Pediatric", [("PEDS-A", "Pediatric General Ward", "Pediatric"), ("PEDS-B", "Pediatric Step-Down", "Pediatric")]),
        ]

        dept_map: dict[str, Department] = {}
        ward_list: list[Ward] = []
        beds_by_dept: dict[str, list[Bed]] = {}

        for code, name, floor, avg_clean, default_cat, wards_spec in dept_specs:
            dept = Department(
                hospital_id=hospital.id,
                code=code,
                name=name,
                floor=floor,
                avg_cleaning_minutes=avg_clean,
                is_active=True,
            )
            db.add(dept)
            db.flush()
            dept_map[name] = dept
            beds_by_dept[name] = []

            for w_idx, (w_code, w_name, w_type) in enumerate(wards_spec):
                ward = Ward(
                    department_id=dept.id,
                    code=w_code,
                    name=w_name,
                    ward_type=w_type,
                    capacity=5,
                )
                db.add(ward)
                db.flush()
                ward_list.append(ward)

                for r_idx in range(1, 3):
                    room_num = f"{code[0]}{w_idx + 1}0{r_idx}"
                    is_iso = (r_idx == 2 and w_idx == 1 and name in ("ICU", "General Medicine"))
                    room = Room(
                        ward_id=ward.id,
                        room_number=room_num,
                        room_type="Isolation" if is_iso else w_type,
                        is_isolation=is_iso,
                    )
                    db.add(room)
                    db.flush()

                    beds_in_room = 3 if r_idx == 1 else 2
                    for b_idx in range(1, beds_in_room + 1):
                        bed_code = f"{w_code}-{room_num}-B{b_idx}"
                        cat = "Isolation" if is_iso else default_cat
                        bed = Bed(
                            bed_code=bed_code,
                            hospital_id=hospital.id,
                            department_id=dept.id,
                            ward_id=ward.id,
                            room_id=room.id,
                            bed_category=cat,
                            status="Available",
                            cleaning_status="Clean",
                            maintenance_status="Operational",
                        )
                        db.add(bed)
                        db.flush()
                        beds_by_dept[name].append(bed)

        # 4. Users (all demo accounts)
        demo_users = [
            ("admin@bedflow.ai", "Dr. Elena Vance (Admin)", "Admin@1234", "admin", None, None),
            ("doctor@bedflow.ai", "Dr. Marcus Sterling", "Doctor@1234", "doctor", dept_map["Cardiology"].id, None),
            ("doctor2@bedflow.ai", "Dr. Priya Nair", "Doctor@1234", "doctor", dept_map["ICU"].id, None),
            ("nurse@bedflow.ai", "Sarah Jenkins, RN", "Nurse@1234", "nurse", dept_map["General Medicine"].id, ward_list[4].id),
            ("housekeeping@bedflow.ai", "Carlos Mendez", "House@1234", "housekeeping", None, None),
            ("reception@bedflow.ai", "Hannah Brooks", "Recep@1234", "reception", None, None),
        ]
        user_map: dict[str, User] = {}
        for email, full_name, pwd, role_name, d_id, w_id in demo_users:
            u = User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(pwd),
                role_id=role_map[role_name].id,
                hospital_id=hospital.id,
                department_id=d_id,
                ward_id=w_id,
                is_active=True,
            )
            db.add(u)
            db.flush()
            user_map[email] = u

        admin_user = user_map["admin@bedflow.ai"]
        doc1 = user_map["doctor@bedflow.ai"]
        doc2 = user_map["doctor2@bedflow.ai"]
        hk_user = user_map["housekeeping@bedflow.ai"]
        recep_user = user_map["reception@bedflow.ai"]

        # 5. Register ML Models from active_manifest.json if present
        manifest_path = Path(settings.ML_ARTIFACTS_DIR) / "active_manifest.json"
        d_version = "discharge_v1_initial"
        c_version = "cleaning_v1_initial"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for key, m_type in [("active_discharge_path", "discharge_duration"), ("active_cleaning_path", "cleaning_duration")]:
                p = Path(manifest[key])
                if p.exists():
                    bundle = joblib.load(p)
                    metrics = bundle.get("metrics", {})
                    mv = PredictionModelVersion(
                        version_tag=bundle["version_tag"],
                        model_type=m_type,
                        algorithm=bundle["algorithm"],
                        artifact_path=str(p),
                        training_records_count=bundle.get("training_records_count", 1200),
                        mae_hours=metrics.get("mae"),
                        rmse_hours=metrics.get("rmse"),
                        r2_score=metrics.get("r2"),
                        metrics_json={
                            "metrics": metrics,
                            "comparison": bundle.get("comparison", []),
                            "feature_importance": bundle.get("feature_importance", {}),
                        },
                        is_synthetic_trained=True,
                        is_active=True,
                        trained_by_user_id=admin_user.id,
                    )
                    db.add(mv)
                    if m_type == "discharge_duration":
                        d_version = bundle["version_tag"]
                    else:
                        c_version = bundle["version_tag"]
            db.flush()

        predictor = BedTurnoverPredictor(settings.ML_ARTIFACTS_DIR)

        # 6. Historical Discharged Patients (past 14 days) for analytics & prediction accuracy charts
        diagnoses_by_dept = {
            "Cardiology": [("Acute Coronary Observation", "Cardiovascular", "Medical"), ("Atrial Fibrillation Management", "Cardiovascular", "Medical"), ("Post-PCI Recovery", "Cardiovascular", "Surgical")],
            "Orthopedics": [("Hip Arthroplasty Recovery", "Musculoskeletal", "Surgical"), ("Knee Replacement Care", "Musculoskeletal", "Surgical"), ("Femur Fracture Stabilization", "Musculoskeletal", "Rehabilitation")],
            "General Medicine": [("Community Pneumonia", "Respiratory", "Medical"), ("Diabetic Ketoacidosis", "Gastrointestinal", "Medical"), ("Sepsis Recovery", "Infectious", "Medical")],
            "ICU": [("Respiratory Failure Support", "Respiratory", "Intensive Care"), ("Post-Operative Critical Care", "Cardiovascular", "Intensive Care"), ("Neurologic Monitoring", "Neurological", "Intensive Care")],
            "Emergency": [("Chest Pain Rule-Out", "Cardiovascular", "Observation"), ("Acute Dehydration", "Gastrointestinal", "Observation"), ("Minor Trauma Observation", "Musculoskeletal", "Observation")],
            "Pediatrics": [("Pediatric Bronchiolitis", "Pediatric Care", "Medical"), ("Acute Gastroenteritis", "Pediatric Care", "Medical"), ("Pediatric Asthma Exacerbation", "Pediatric Care", "Observation")],
        }
        dept_avg_los = {"Cardiology": 76.0, "Orthopedics": 92.0, "General Medicine": 64.0, "ICU": 118.0, "Emergency": 26.0, "Pediatrics": 48.0}

        patient_counter = 1001
        all_depts = list(dept_map.keys())

        for h_idx in range(28):
            d_name = all_depts[h_idx % len(all_depts)]
            dept = dept_map[d_name]
            bed = beds_by_dept[d_name][h_idx % len(beds_by_dept[d_name])]
            diag, diag_cat, treat_cat = rng.choice(diagnoses_by_dept[d_name])
            age = rng.randint(2, 16) if d_name == "Pediatrics" else rng.randint(24, 86)
            adm_at = now - timedelta(days=rng.randint(3, 18), hours=rng.randint(0, 20))
            actual_los_h = rng.uniform(18.0, dept_avg_los[d_name] * 1.15)
            actual_dis_at = adm_at + timedelta(hours=actual_los_h)
            if actual_dis_at > now - timedelta(hours=2):
                actual_dis_at = now - timedelta(hours=rng.randint(3, 24))
                adm_at = actual_dis_at - timedelta(hours=actual_los_h)

            pred_err_h = rng.gauss(0.0, 3.2)
            pred_dis_at = actual_dis_at + timedelta(hours=pred_err_h)
            clean_mins = dept.avg_cleaning_minutes + rng.randint(-6, 15)
            actual_ready_at = actual_dis_at + timedelta(minutes=clean_mins)
            pred_ready_at = pred_dis_at + timedelta(minutes=dept.avg_cleaning_minutes)

            p = Patient(
                mrn=f"SYN-{patient_counter}",
                full_name=f"Synthetic Patient {patient_counter}",
                age=age,
                gender=rng.choice(["Female", "Male"]),
                department_id=dept.id,
                ward_id=bed.ward_id,
                current_status="Discharged",
                admission_type=rng.choice(["Emergency", "Urgent", "Elective"]),
                primary_diagnosis=diag,
                diagnosis_category=diag_cat,
                treatment_category=treat_cat,
                clinical_indicators={"stability": 9, "oxygen": False, "vitals_stable": True},
                attending_doctor_id=doc2.id if d_name in ("ICU", "Emergency") else doc1.id,
                is_synthetic=True,
            )
            db.add(p)
            db.flush()
            patient_counter += 1

            adm = Admission(
                patient_id=p.id,
                hospital_id=hospital.id,
                department_id=dept.id,
                ward_id=bed.ward_id,
                attending_doctor_id=p.attending_doctor_id,
                admission_type=p.admission_type,
                severity_score=rng.randint(1, 4),
                status="Discharged",
                admitted_at=adm_at,
                expected_discharge_at=pred_dis_at,
                actual_discharge_at=actual_dis_at,
            )
            db.add(adm)
            db.flush()

            db.add(
                BedAssignment(
                    bed_id=bed.id,
                    admission_id=adm.id,
                    patient_id=p.id,
                    assigned_by_user_id=recep_user.id,
                    assigned_at=adm_at,
                    released_at=actual_dis_at,
                    release_reason="Discharged",
                    is_active=False,
                )
            )
            db.add(
                DischargeRecord(
                    admission_id=adm.id,
                    patient_id=p.id,
                    bed_id=bed.id,
                    initiated_by_user_id=p.attending_doctor_id or doc1.id,
                    approved_by_user_id=p.attending_doctor_id or doc1.id,
                    status="Completed",
                    predicted_discharge_at=pred_dis_at,
                    approved_at=actual_dis_at - timedelta(minutes=30),
                    actual_discharge_at=actual_dis_at,
                    variance_hours=round((actual_dis_at - pred_dis_at).total_seconds() / 3600.0, 2),
                )
            )
            db.add(
                HousekeepingTask(
                    bed_id=bed.id,
                    department_id=dept.id,
                    ward_id=bed.ward_id,
                    assigned_to_user_id=hk_user.id,
                    cleaning_type="Standard Sanitization",
                    status="Completed",
                    priority="Normal",
                    estimated_duration_minutes=dept.avg_cleaning_minutes,
                    actual_duration_minutes=clean_mins,
                    discharge_timestamp=actual_dis_at,
                    created_at=actual_dis_at,
                    started_at=actual_dis_at + timedelta(minutes=4),
                    completed_at=actual_ready_at,
                )
            )
            db.add(
                PredictionRecord(
                    admission_id=adm.id,
                    patient_id=p.id,
                    bed_id=bed.id,
                    department_id=dept.id,
                    discharge_model_version=d_version,
                    cleaning_model_version=c_version,
                    predicted_remaining_stay_hours=round(max(2.0, (pred_dis_at - (adm_at + timedelta(hours=actual_los_h * 0.5))).total_seconds() / 3600.0), 2),
                    predicted_discharge_at=pred_dis_at,
                    predicted_cleaning_minutes=dept.avg_cleaning_minutes,
                    operational_delay_minutes=0,
                    predicted_bed_ready_at=pred_ready_at,
                    confidence_lower_at=pred_dis_at - timedelta(hours=4),
                    confidence_upper_at=pred_dis_at + timedelta(hours=5),
                    confidence_score=0.84,
                    is_baseline_fallback=False,
                    is_demonstration=True,
                    contributing_factors=[{"feature": "clinical_stability_score", "label": "Clinical stability improving", "impact_hours": -4.2, "direction": "reduces_stay"}],
                    actual_discharge_at=actual_dis_at,
                    actual_bed_ready_at=actual_ready_at,
                    generated_at=adm_at + timedelta(hours=actual_los_h * 0.5),
                )
            )
            bed.last_occupied_at = adm_at
            bed.last_discharge_at = actual_dis_at

        db.flush()

        # 7. Active Bed States & Currently Admitted Synthetic Patients
        # Distribute 60 beds: ~36 Occupied/Discharge Pending, ~10 Available/Ready, ~7 Cleaning, ~3 Maintenance, ~4 Reserved
        for d_name, d_beds in beds_by_dept.items():
            dept = dept_map[d_name]
            for idx, bed in enumerate(d_beds):
                if idx < 5:
                    # Occupied or Discharge Pending
                    is_pending = idx == 4
                    bed.status = "Discharge Pending" if is_pending else "Occupied"
                    bed.cleaning_status = "In Use"
                    diag, diag_cat, treat_cat = rng.choice(diagnoses_by_dept[d_name])
                    age = rng.randint(2, 16) if d_name == "Pediatrics" else rng.randint(25, 88)
                    los_so_far_h = rng.uniform(8.0, dept_avg_los[d_name] * 0.8)
                    adm_at = now - timedelta(hours=los_so_far_h)
                    bed.last_occupied_at = adm_at

                    stability = rng.randint(7, 9) if is_pending else rng.randint(3, 8)
                    readiness = rng.randint(8, 10) if is_pending else rng.randint(3, 7)
                    oxy = (d_name == "ICU") and not is_pending
                    vitals_ok = stability >= 4
                    severity = 4 if d_name == "ICU" else rng.randint(1, 4)
                    comorb = rng.randint(0, 4)
                    doc_est_h = round(rng.uniform(2.0, 10.0) if is_pending else rng.uniform(8.0, 48.0), 1)

                    p = Patient(
                        mrn=f"SYN-{patient_counter}",
                        full_name=f"Synthetic Patient {patient_counter}",
                        age=age,
                        gender=rng.choice(["Female", "Male"]),
                        department_id=dept.id,
                        ward_id=bed.ward_id,
                        current_status="Discharge Assessment" if is_pending else rng.choice(["Under Treatment", "Recovering"]),
                        admission_type="Emergency" if d_name in ("Emergency", "ICU") else rng.choice(["Emergency", "Urgent", "Elective"]),
                        primary_diagnosis=diag,
                        diagnosis_category=diag_cat,
                        treatment_category=treat_cat,
                        clinical_indicators={
                            "stability": stability,
                            "oxygen": oxy,
                            "vitals_stable": vitals_ok,
                            "mobility": "Independent" if stability >= 7 else "Assisted",
                        },
                        attending_doctor_id=doc2.id if d_name in ("ICU", "Emergency") else doc1.id,
                        is_synthetic=True,
                    )
                    db.add(p)
                    db.flush()
                    patient_counter += 1

                    adm = Admission(
                        patient_id=p.id,
                        hospital_id=hospital.id,
                        department_id=dept.id,
                        ward_id=bed.ward_id,
                        attending_doctor_id=p.attending_doctor_id,
                        admission_type=p.admission_type,
                        severity_score=severity,
                        status=p.current_status,
                        admitted_at=adm_at,
                        expected_discharge_at=now + timedelta(hours=doc_est_h),
                    )
                    db.add(adm)
                    db.flush()

                    db.add(
                        BedAssignment(
                            bed_id=bed.id,
                            admission_id=adm.id,
                            patient_id=p.id,
                            assigned_by_user_id=recep_user.id,
                            assigned_at=adm_at,
                            is_active=True,
                        )
                    )
                    db.add(
                        PatientProgress(
                            patient_id=p.id,
                            admission_id=adm.id,
                            recorded_by_user_id=p.attending_doctor_id,
                            clinical_stability_score=stability,
                            mobility_status="Independent" if stability >= 7 else "Assisted",
                            oxygen_dependency=oxy,
                            vitals_stable=vitals_ok,
                            comorbidities_count=comorb,
                            progress_note="Patient progressing per care plan; routine rounding completed.",
                            doctor_expected_discharge_at=now + timedelta(hours=doc_est_h),
                            recorded_at=now - timedelta(hours=1),
                        )
                    )
                    if is_pending:
                        db.add(
                            DischargeAssessment(
                                admission_id=adm.id,
                                patient_id=p.id,
                                assessed_by_user_id=p.attending_doctor_id or doc1.id,
                                readiness_status="Ready for Discharge",
                                readiness_score=readiness,
                                medication_reconciled=True,
                                follow_up_arranged=True,
                                assessed_at=now - timedelta(minutes=40),
                            )
                        )

                    # Generate live ML prediction
                    d_feats = {
                        "age": p.age,
                        "department": dept.name,
                        "admission_type": adm.admission_type,
                        "diagnosis_category": p.diagnosis_category,
                        "treatment_category": p.treatment_category,
                        "bed_category": bed.bed_category,
                        "los_so_far_hours": round(los_so_far_h, 2),
                        "clinical_stability_score": stability,
                        "mobility_status": "Independent" if stability >= 7 else "Assisted",
                        "oxygen_dependency": int(oxy),
                        "vitals_stable": int(vitals_ok),
                        "comorbidities_count": comorb,
                        "severity_score": severity,
                        "readiness_score": readiness,
                        "doctor_est_remaining_hours": doc_est_h,
                        "dept_historical_avg_los_hours": dept_avg_los[d_name],
                        "admission_hour": adm_at.hour,
                        "admission_dayofweek": adm_at.weekday(),
                        "admission_month": adm_at.month,
                    }
                    c_feats = {
                        "department": dept.name,
                        "bed_category": bed.bed_category,
                        "cleaning_type": "Isolation Terminal Clean" if bed.bed_category == "Isolation" else "Standard Sanitization",
                        "is_isolation": int(bed.bed_category == "Isolation"),
                        "dept_avg_cleaning_minutes": dept.avg_cleaning_minutes,
                        "maintenance_flag": 0,
                        "shift_hour": now.hour,
                        "dayofweek": now.weekday(),
                    }
                    pred = predictor.predict_turnover(d_feats, c_feats, operational_delay_minutes=0, reference_time=now)
                    db.add(
                        PredictionRecord(
                            admission_id=adm.id,
                            patient_id=p.id,
                            bed_id=bed.id,
                            department_id=dept.id,
                            **pred,
                        )
                    )
                    adm.expected_discharge_at = pred["predicted_discharge_at"]

                elif idx == 5:
                    # Housekeeping queue (Awaiting Cleaning or Cleaning in Progress)
                    if d_name in ("Cardiology", "ICU", "Emergency"):
                        bed.status = "Awaiting Cleaning"
                        bed.cleaning_status = "Needs Cleaning"
                        dis_ts = now - timedelta(minutes=rng.randint(15, 55))
                        bed.last_discharge_at = dis_ts
                        db.add(
                            HousekeepingTask(
                                bed_id=bed.id,
                                department_id=dept.id,
                                ward_id=bed.ward_id,
                                cleaning_type="Isolation Terminal Clean" if bed.bed_category == "Isolation" else "Standard Sanitization",
                                status="Pending",
                                priority="High" if d_name in ("ICU", "Emergency") else "Normal",
                                estimated_duration_minutes=dept.avg_cleaning_minutes,
                                discharge_timestamp=dis_ts,
                                created_at=dis_ts,
                            )
                        )
                    else:
                        bed.status = "Cleaning in Progress"
                        bed.cleaning_status = "In Progress"
                        dis_ts = now - timedelta(minutes=38)
                        bed.last_discharge_at = dis_ts
                        db.add(
                            HousekeepingTask(
                                bed_id=bed.id,
                                department_id=dept.id,
                                ward_id=bed.ward_id,
                                assigned_to_user_id=hk_user.id,
                                cleaning_type="Standard Sanitization",
                                status="In Progress",
                                priority="Normal",
                                estimated_duration_minutes=dept.avg_cleaning_minutes,
                                discharge_timestamp=dis_ts,
                                created_at=dis_ts,
                                started_at=dis_ts + timedelta(minutes=8),
                            )
                        )
                elif idx == 6:
                    # Under Maintenance in 3 depts, Available in others
                    if d_name in ("Orthopedics", "General Medicine"):
                        bed.status = "Under Maintenance"
                        bed.maintenance_status = "Repair Needed"
                        db.add(
                            MaintenanceRecord(
                                bed_id=bed.id,
                                reported_by_user_id=hk_user.id,
                                issue_type="Bed Rail Actuator Check" if d_name == "Orthopedics" else "Oxygen Wall Valve Calibration",
                                description="Scheduled biomedical & frame inspection before next patient assignment.",
                                severity="Medium",
                                status="Open",
                            )
                        )
                    else:
                        bed.status = "Available"
                        bed.cleaning_status = "Clean"
                elif idx == 7:
                    bed.status = "Ready for Assignment" if d_name in ("Cardiology", "General Medicine", "Pediatrics") else "Reserved"
                else:
                    bed.status = "Available"

                db.add(
                    BedStatusHistory(
                        bed_id=bed.id,
                        previous_status=None,
                        new_status=bed.status,
                        changed_by_user_id=admin_user.id,
                        reason="Initial operational state",
                        changed_at=now - timedelta(hours=2),
                    )
                )

        # 8. Admission Requests (Waiting List)
        waiting_specs = [
            ("Emergency", "Emergency", "Acute Chest Pain", "Cardiovascular", "Observation", "ICU", 64, "Female"),
            ("Cardiology", "Urgent", "Unstable Angina", "Cardiovascular", "Medical", "Telemetry", 71, "Male"),
            ("ICU", "Emergency", "Post-Op Ventilator Support", "Respiratory", "Intensive Care", "ICU", 58, "Male"),
            ("Orthopedics", "Elective", "Total Knee Arthroplasty", "Musculoskeletal", "Surgical", "Standard", 66, "Female"),
            ("General Medicine", "Standard", "Febrile Neutropenia", "Infectious", "Medical", "Isolation", 49, "Male"),
        ]
        for idx, (d_name, prio, diag, d_cat, t_cat, bed_cat, age, gender) in enumerate(waiting_specs):
            dept = dept_map[d_name]
            p = Patient(
                mrn=f"SYN-{patient_counter}",
                full_name=f"Synthetic Patient {patient_counter}",
                age=age,
                gender=gender,
                department_id=dept.id,
                current_status="Admitted",
                admission_type=prio if prio in ("Emergency", "Urgent", "Elective") else "Urgent",
                primary_diagnosis=diag,
                diagnosis_category=d_cat,
                treatment_category=t_cat,
                is_synthetic=True,
            )
            db.add(p)
            db.flush()
            patient_counter += 1
            db.add(
                AdmissionRequest(
                    patient_id=p.id,
                    department_id=dept.id,
                    preferred_bed_category=bed_cat,
                    priority=prio,
                    priority_assigned_by_user_id=doc1.id,
                    requested_by_user_id=recep_user.id,
                    status="Waiting",
                    estimated_wait_minutes=35 + idx * 25,
                    notes=f"Awaiting {bed_cat} bed in {d_name}. Priority set by clinical team.",
                    requested_at=now - timedelta(minutes=20 + idx * 18),
                )
            )

        # 9. Role-based Notifications (deduplicated)
        notifs = [
            ("housekeeping", "cleaning_required", "warning", "3 Beds Awaiting Sanitization", "CARD, ICU, and EMER have beds queued for terminal/standard cleaning.", "seed:hk:queue"),
            ("admin", "high_occupancy", "warning", "ICU & Cardiology High Occupancy Alert", "ICU occupancy is above 80%; predicted discharges expected in next 6–12h.", "seed:admin:occ"),
            ("reception", "bed_ready", "info", "3 Beds Ready for Assignment", "Ready beds available across Cardiology, General Medicine, and Pediatrics.", "seed:recep:ready"),
            ("doctor", "discharge_readiness", "info", "Patients Ready for Discharge Review", "6 patients across wards are flagged Discharge Pending for clinician approval.", "seed:doc:review"),
        ]
        for role_n, cat, sev, title, msg, dkey in notifs:
            db.add(
                Notification(
                    target_role=role_n,
                    category=cat,
                    severity=sev,
                    title=title,
                    message=msg,
                    dedup_key=dkey,
                )
            )

        # 10. Audit Log
        db.add(
            AuditLog(
                user_id=admin_user.id,
                user_email=admin_user.email,
                action="SYSTEM_SEED_COMPLETED",
                entity_type="hospital",
                entity_id=str(hospital.id),
                details={"beds_seeded": 60, "synthetic_patients": patient_counter - 1001},
            )
        )

        db.commit()
        return {"status": "seeded", "beds": 60, "patients": patient_counter - 1001}


if __name__ == "__main__":
    res = seed_database()
    print(json.dumps(res, indent=2))
