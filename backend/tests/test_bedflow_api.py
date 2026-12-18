"""Comprehensive backend API, RBAC, business rules, and E2E workflow tests."""

from __future__ import annotations

from pathlib import Path
import sys
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.database import Base, get_db  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Bed,
    Department,
    Hospital,
    Permission,
    Role,
    Room,
    User,
    Ward,
)
from database.seed.seed_data import ROLE_META, ROLE_PERMISSIONS  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_bedflow.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    # Seed minimal RBAC + facility + users for isolated tests
    with TestingSessionLocal() as db:
        perm_map = {}
        for code in sorted({c for codes in ROLE_PERMISSIONS.values() for c in codes}):
            perm = Permission(code=code, description=code)
            db.add(perm)
            perm_map[code] = perm
        db.flush()

        role_map = {}
        for r_name, codes in ROLE_PERMISSIONS.items():
            disp, desc = ROLE_META[r_name]
            role = Role(name=r_name, display_name=disp, description=desc, permissions=[perm_map[c] for c in codes])
            db.add(role)
            role_map[r_name] = role
        db.flush()

        hosp = Hospital(code="TEST", name="Test General Hospital", timezone="UTC", total_licensed_beds=10)
        db.add(hosp)
        db.flush()

        dept = Department(hospital_id=hosp.id, code="GMED", name="General Medicine", floor="2", avg_cleaning_minutes=40)
        db.add(dept)
        db.flush()

        ward = Ward(department_id=dept.id, code="GMED-A", name="Med Ward A", ward_type="General", capacity=10)
        db.add(ward)
        db.flush()

        room = Room(ward_id=ward.id, room_number="201", room_type="Standard", is_isolation=False)
        db.add(room)
        db.flush()

        for idx in range(1, 5):
            db.add(
                Bed(
                    bed_code=f"GMED-201-B{idx}",
                    hospital_id=hosp.id,
                    department_id=dept.id,
                    ward_id=ward.id,
                    room_id=room.id,
                    bed_category="Standard",
                    status="Available",
                    cleaning_status="Clean",
                    maintenance_status="Operational",
                )
            )

        for email, name, pwd, r_name in [
            ("admin@bedflow.ai", "Admin User", "Admin@1234", "admin"),
            ("doctor@bedflow.ai", "Dr. Tester", "Doctor@1234", "doctor"),
            ("nurse@bedflow.ai", "Nurse Tester", "Nurse@1234", "nurse"),
            ("housekeeping@bedflow.ai", "HK Tester", "House@1234", "housekeeping"),
            ("reception@bedflow.ai", "Recep Tester", "Recep@1234", "reception"),
        ]:
            db.add(
                User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(pwd),
                    role_id=role_map[r_name].id,
                    hospital_id=hosp.id,
                    department_id=dept.id,
                    is_active=True,
                )
            )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    rate_limiter.reset()
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_authentication_and_rbac_guards(client: TestClient):
    # Unauthenticated request rejected
    assert client.get("/api/dashboard/overview").status_code == 401

    # Invalid password rejected
    bad = client.post("/api/auth/login", json={"email": "admin@bedflow.ai", "password": "WrongPassword"})
    assert bad.status_code == 401

    # Housekeeping cannot view patients or approve discharges
    hk_headers = _login(client, "housekeeping@bedflow.ai", "House@1234")
    assert client.get("/api/patients", headers=hk_headers).status_code == 403
    assert client.get("/api/housekeeping/tasks", headers=hk_headers).status_code == 200

    # Nurse cannot manage ML models or users
    nurse_headers = _login(client, "nurse@bedflow.ai", "Nurse@1234")
    assert client.get("/api/users", headers=nurse_headers).status_code == 403


def test_critical_bed_assignment_and_maintenance_rules(client: TestClient):
    admin_h = _login(client, "admin@bedflow.ai", "Admin@1234")
    recep_h = _login(client, "reception@bedflow.ai", "Recep@1234")

    beds = client.get("/api/beds", headers=admin_h).json()["items"]
    bed1, bed2 = beds[0], beds[1]
    dept_id = bed1["department_id"]

    # Register Patient 1 assigned to bed1
    p1 = client.post(
        "/api/patients",
        headers=recep_h,
        json={
            "full_name": "Synthetic Patient A",
            "age": 60,
            "gender": "Female",
            "department_id": dept_id,
            "admission_type": "Urgent",
            "primary_diagnosis": "Pneumonia",
            "bed_id": bed1["id"],
            "admit_immediately": True,
        },
    )
    assert p1.status_code == 201, p1.text

    # Register Patient 2 without bed, then try assigning to occupied bed1 -> must fail 409
    p2 = client.post(
        "/api/patients",
        headers=recep_h,
        json={
            "full_name": "Synthetic Patient B",
            "age": 48,
            "gender": "Male",
            "department_id": dept_id,
            "admission_type": "Elective",
            "primary_diagnosis": "Observation",
            "admit_immediately": True,
        },
    )
    assert p2.status_code == 201
    p2_adm_id = p2.json()["active_admission_id"]
    dup = client.post(f"/api/admissions/{p2_adm_id}/assign-bed", headers=recep_h, json={"bed_id": bed1["id"]})
    assert dup.status_code == 409

    # Place bed2 under maintenance -> assigning bed2 must fail 409
    m_res = client.post(
        f"/api/beds/{bed2['id']}/status",
        headers=admin_h,
        json={"new_status": "Under Maintenance", "reason": "Sensor calibration"},
    )
    assert m_res.status_code == 200
    assert m_res.json()["status"] == "Under Maintenance"

    assign_maint = client.post(f"/api/admissions/{p2_adm_id}/assign-bed", headers=recep_h, json={"bed_id": bed2["id"]})
    assert assign_maint.status_code == 409


def test_end_to_end_hospital_turnover_workflow(client: TestClient):
    """Covers the complete Definition of Done end-to-end hospital lifecycle."""
    admin_h = _login(client, "admin@bedflow.ai", "Admin@1234")
    doc_h = _login(client, "doctor@bedflow.ai", "Doctor@1234")
    nurse_h = _login(client, "nurse@bedflow.ai", "Nurse@1234")
    hk_h = _login(client, "housekeeping@bedflow.ai", "House@1234")
    recep_h = _login(client, "reception@bedflow.ai", "Recep@1234")

    # 1. Admin configures new department, ward, room, bed
    dept = client.post(
        "/api/departments",
        headers=admin_h,
        json={"hospital_id": 1, "code": f"C{uuid.uuid4().hex[:4]}", "name": "Cardiology Unit", "avg_cleaning_minutes": 45},
    ).json()
    ward = client.post(
        "/api/wards",
        headers=admin_h,
        json={"department_id": dept["id"], "code": "CARD-W1", "name": "Cardiac Ward 1", "capacity": 5},
    ).json()
    room = client.post(
        "/api/rooms",
        headers=admin_h,
        json={"ward_id": ward["id"], "room_number": "301", "room_type": "Telemetry"},
    ).json()
    bed = client.post(
        "/api/beds",
        headers=admin_h,
        json={
            "bed_code": "CARD-W1-301-B1",
            "hospital_id": 1,
            "department_id": dept["id"],
            "ward_id": ward["id"],
            "room_id": room["id"],
            "bed_category": "Telemetry",
        },
    ).json()
    assert bed["status"] == "Available"

    # 2. Reception registers & admits patient and assigns to bed
    patient_res = client.post(
        "/api/patients",
        headers=recep_h,
        json={
            "full_name": "Synthetic Patient E2E",
            "age": 67,
            "gender": "Male",
            "department_id": dept["id"],
            "admission_type": "Urgent",
            "primary_diagnosis": "Post-PCI Monitoring",
            "diagnosis_category": "Cardiovascular",
            "treatment_category": "Medical",
            "severity_score": 2,
            "bed_id": bed["id"],
            "admit_immediately": True,
        },
    )
    assert patient_res.status_code == 201
    patient = patient_res.json()
    assert patient["assigned_bed_code"] == "CARD-W1-301-B1"
    assert patient["latest_prediction"] is not None
    adm_id = patient["active_admission_id"]

    # Predictions must NOT alter bed or patient status
    bed_check = client.get(f"/api/beds/{bed['id']}", headers=admin_h).json()
    assert bed_check["status"] == "Occupied"

    # 3. Doctor updates progress and discharge readiness -> system updates prediction
    prog = client.post(
        f"/api/patients/{patient['id']}/progress",
        headers=doc_h,
        json={
            "clinical_stability_score": 9,
            "mobility_status": "Independent",
            "oxygen_dependency": False,
            "vitals_stable": True,
            "progress_note": "Stable telemetry; ready for discharge assessment",
        },
    )
    assert prog.status_code == 200
    assert "updated_prediction" in prog.json()

    assess = client.post(
        f"/api/patients/{patient['id']}/assessments",
        headers=doc_h,
        json={"readiness_status": "Ready for Discharge", "readiness_score": 9, "medication_reconciled": True, "follow_up_arranged": True},
    )
    assert assess.status_code == 200

    # 4. Initiate discharge, verify nurse CANNOT approve, Doctor CAN approve
    init_dis = client.post(
        "/api/discharges",
        headers=nurse_h,
        json={"admission_id": adm_id, "discharge_summary": "Ready for home", "approve_immediately": False},
    )
    assert init_dis.status_code == 201
    dis_id = init_dis.json()["id"]

    nurse_approve = client.post(f"/api/discharges/{dis_id}/approve", headers=nurse_h)
    assert nurse_approve.status_code == 403

    doc_approve = client.post(f"/api/discharges/{dis_id}/approve?complete_now=true", headers=doc_h)
    assert doc_approve.status_code == 200
    assert doc_approve.json()["status"] == "Completed"
    assert doc_approve.json()["actual_discharge_at"] is not None

    # 5. Bed must now be Awaiting Cleaning and cannot skip straight to Available
    bed_after_dis = client.get(f"/api/beds/{bed['id']}", headers=admin_h).json()
    assert bed_after_dis["status"] == "Awaiting Cleaning"
    skip_clean = client.post(f"/api/beds/{bed['id']}/status", headers=admin_h, json={"new_status": "Available"})
    assert skip_clean.status_code == 409

    # 6. Housekeeping starts and completes cleaning -> Bed becomes Ready for Assignment
    tasks = client.get("/api/housekeeping/tasks?status=Pending", headers=hk_h).json()
    bed_task = next(t for t in tasks if t["bed_id"] == bed["id"])
    assert client.post(f"/api/housekeeping/tasks/{bed_task['id']}/start", headers=hk_h).status_code == 200
    done_task = client.post(f"/api/housekeeping/tasks/{bed_task['id']}/complete", headers=hk_h)
    assert done_task.status_code == 200

    bed_ready = client.get(f"/api/beds/{bed['id']}", headers=admin_h).json()
    assert bed_ready["status"] == "Ready for Assignment"

    # 7. Dashboard, Forecast, and Analytics CSV/PDF reports reflect live state
    dash = client.get("/api/dashboard/overview", headers=admin_h)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_beds"] >= 5

    forecast = client.get("/api/predictions/forecast", headers=admin_h)
    assert forecast.status_code == 200
    assert len(forecast.json()["windows"]) == 5

    csv_resp = client.get("/api/analytics/export?format=csv", headers=admin_h)
    assert csv_resp.status_code == 200
    assert "BedFlow AI" in csv_resp.text

    pdf_resp = client.get("/api/analytics/export?format=pdf", headers=admin_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"
