"""Create and seed the clinic SQLite database."""

from __future__ import annotations

import os
import random
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Sequence

try:
    from faker import Faker
except ImportError:  # pragma: no cover - local fallback when faker is unavailable
    class Faker:  # type: ignore[no-redef]
        """Minimal fallback faker implementation."""

        _first_names = [
            "Aarav",
            "Diya",
            "Ishaan",
            "Meera",
            "Kabir",
            "Anaya",
            "Rohan",
            "Priya",
            "Arjun",
            "Neha",
        ]
        _last_names = [
            "Sharma",
            "Patel",
            "Gupta",
            "Singh",
            "Khan",
            "Iyer",
            "Nair",
            "Das",
            "Verma",
            "Mehta",
        ]

        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            self._random = random.Random()

        def seed_instance(self, seed: int) -> None:
            self._random.seed(seed)

        def first_name(self) -> str:
            return self._random.choice(self._first_names)

        def last_name(self) -> str:
            return self._random.choice(self._last_names)

        def date_of_birth(self, minimum_age: int = 1, maximum_age: int = 90) -> date:
            age = self._random.randint(minimum_age, maximum_age)
            days_old = age * 365 + self._random.randint(0, 364)
            return (TODAY - timedelta(days=days_old)).date()

DB_PATH = Path(os.getenv("DATABASE_PATH", "./clinic.db"))
RANDOM_SEED = int(os.getenv("SEED", "42"))
TODAY = datetime.now()

INDIAN_CITIES = [
    "Delhi",
    "Mumbai",
    "Bengaluru",
    "Chennai",
    "Hyderabad",
    "Kolkata",
    "Pune",
    "Ahmedabad",
    "Jaipur",
]

SPECIALIZATIONS = [
    ("Dermatology", "Skin Care"),
    ("Cardiology", "Heart Center"),
    ("Orthopedics", "Bone & Joint"),
    ("General", "General Medicine"),
    ("Pediatrics", "Child Health"),
]

APPOINTMENT_STATUSES = [
    ("Completed", 0.78),
    ("Scheduled", 0.12),
    ("Cancelled", 0.06),
    ("No-Show", 0.04),
]

INVOICE_STATUSES = [
    ("Paid", 0.52),
    ("Pending", 0.30),
    ("Overdue", 0.18),
]

TREATMENT_NAMES = [
    "Consultation",
    "Follow-up",
    "Blood Test",
    "ECG",
    "X-Ray",
    "Physiotherapy",
    "Vaccination",
    "Prescription Review",
    "Minor Procedure",
    "Health Screening",
]


def _choice_with_weights(items: Sequence[tuple[str, float]]) -> str:
    """Choose a value from weighted options."""
    labels = [item[0] for item in items]
    weights = [item[1] for item in items]
    return random.choices(labels, weights=weights, k=1)[0]


def _random_date_within_last_year() -> datetime:
    """Return a random datetime within the last 12 months."""
    start = TODAY - timedelta(days=365)
    delta = TODAY - start
    seconds = random.randint(0, int(delta.total_seconds()))
    return start + timedelta(seconds=seconds)


def _random_phone() -> str:
    """Generate a simple Indian-style phone number."""
    return f"+91-{random.randint(6000000000, 9999999999)}"


def _safe_insert_many(
    cursor: sqlite3.Cursor,
    query: str,
    rows: Iterable[tuple[Any, ...]],
) -> None:
    """Insert many rows, consuming the iterable exactly once."""
    cursor.executemany(query, list(rows))


@dataclass(frozen=True)
class GeneratedIds:
    """Container for generated primary keys."""

    doctors: list[int]
    patients: list[int]
    appointments: list[int]


def create_schema(connection: sqlite3.Connection) -> None:
    """Create the clinic database schema."""
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")
    cursor.executescript(
        """
        DROP TABLE IF EXISTS treatments;
        DROP TABLE IF EXISTS invoices;
        DROP TABLE IF EXISTS appointments;
        DROP TABLE IF EXISTS patients;
        DROP TABLE IF EXISTS doctors;

        CREATE TABLE patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            date_of_birth TEXT,
            gender TEXT,
            city TEXT,
            registered_date TEXT NOT NULL
        );

        CREATE TABLE doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT NOT NULL,
            department TEXT NOT NULL,
            phone TEXT
        );

        CREATE TABLE appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Scheduled', 'Completed', 'Cancelled', 'No-Show')),
            notes TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        );

        CREATE TABLE treatments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER NOT NULL,
            treatment_name TEXT NOT NULL,
            cost REAL NOT NULL,
            duration_minutes INTEGER NOT NULL,
            FOREIGN KEY (appointment_id) REFERENCES appointments(id)
        );

        CREATE TABLE invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            invoice_date TEXT NOT NULL,
            total_amount REAL NOT NULL,
            paid_amount REAL NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('Paid', 'Pending', 'Overdue')),
            FOREIGN KEY (patient_id) REFERENCES patients(id)
        );
        """
    )
    connection.commit()


def generate_doctors(connection: sqlite3.Connection, fake: Faker) -> list[int]:
    """Insert 15 doctors across the requested specializations."""
    cursor = connection.cursor()
    doctor_rows = []
    for specialization, department in SPECIALIZATIONS:
        for _ in range(3):
            doctor_rows.append(
                (
                    f"Dr. {fake.first_name()} {fake.last_name()}",
                    specialization,
                    department,
                    _random_phone() if random.random() > 0.1 else None,
                )
            )

    _safe_insert_many(
        cursor,
        "INSERT INTO doctors (name, specialization, department, phone) VALUES (?, ?, ?, ?)",
        doctor_rows,
    )
    connection.commit()
    return [row[0] for row in cursor.execute("SELECT id FROM doctors ORDER BY id").fetchall()]


def generate_patients(connection: sqlite3.Connection, fake: Faker) -> list[int]:
    """Insert 200 patients with varied demographics and null optional fields."""
    cursor = connection.cursor()
    patient_rows = []
    genders = ["Male", "Female", "Other"]

    for _ in range(200):
        first_name = fake.first_name()
        last_name = fake.last_name()
        city = random.choice(INDIAN_CITIES)
        dob = fake.date_of_birth(minimum_age=1, maximum_age=90)
        registered_date = _random_date_within_last_year()

        email = (
            f"{first_name.lower()}.{last_name.lower()}{random.randint(1, 999)}@example.com"
            if random.random() > 0.14
            else None
        )
        phone = _random_phone() if random.random() > 0.11 else None
        gender = random.choices(genders, weights=[0.48, 0.49, 0.03], k=1)[0]

        patient_rows.append(
            (
                first_name,
                last_name,
                email,
                phone,
                dob.isoformat(),
                gender,
                city,
                registered_date.isoformat(sep=" ", timespec="seconds"),
            )
        )

    _safe_insert_many(
        cursor,
        """
        INSERT INTO patients (
            first_name,
            last_name,
            email,
            phone,
            date_of_birth,
            gender,
            city,
            registered_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        patient_rows,
    )
    connection.commit()
    return [row[0] for row in cursor.execute("SELECT id FROM patients ORDER BY id").fetchall()]


def generate_appointments(
    connection: sqlite3.Connection,
    patient_ids: Sequence[int],
    doctor_ids: Sequence[int],
) -> list[int]:
    """Insert 500 appointments over the last 12 months."""
    cursor = connection.cursor()
    appointment_rows = []

    popular_patient_ids = list(patient_ids[:20])
    patient_weights = [6 if patient_id in popular_patient_ids else 1 for patient_id in patient_ids]
    popular_doctor_ids = list(doctor_ids[:5])
    doctor_weights = [7 if doctor_id in popular_doctor_ids else 1 for doctor_id in doctor_ids]

    for _ in range(500):
        patient_id = random.choices(patient_ids, weights=patient_weights, k=1)[0]
        doctor_id = random.choices(doctor_ids, weights=doctor_weights, k=1)[0]
        status = _choice_with_weights(APPOINTMENT_STATUSES)
        appointment_date = _random_date_within_last_year()
        if status == "Scheduled" and random.random() > 0.5:
            appointment_date = TODAY - timedelta(days=random.randint(0, 30))

        notes = None
        if random.random() > 0.24:
            notes = random.choice(
                [
                    fake_sentence(),
                    "Patient requested morning slot.",
                    "Follow-up for lab report review.",
                    "Teleconsultation completed.",
                    None,
                ]
            )

        appointment_rows.append(
            (
                patient_id,
                doctor_id,
                appointment_date.isoformat(sep=" ", timespec="seconds"),
                status,
                notes,
            )
        )

    _safe_insert_many(
        cursor,
        """
        INSERT INTO appointments (
            patient_id,
            doctor_id,
            appointment_date,
            status,
            notes
        ) VALUES (?, ?, ?, ?, ?)
        """,
        appointment_rows,
    )
    connection.commit()
    completed_ids = [
        row[0]
        for row in cursor.execute(
            "SELECT id FROM appointments WHERE status = 'Completed' ORDER BY id"
        ).fetchall()
    ]

    if len(completed_ids) < 350:
        remaining_ids = [
            row[0]
            for row in cursor.execute(
                "SELECT id FROM appointments WHERE status != 'Completed' ORDER BY id"
            ).fetchall()
        ]
        needed = 350 - len(completed_ids)
        promote_ids = random.sample(remaining_ids, needed)
        cursor.executemany(
            "UPDATE appointments SET status = 'Completed' WHERE id = ?",
            [(appointment_id,) for appointment_id in promote_ids],
        )
        connection.commit()
        completed_ids.extend(promote_ids)

    return completed_ids[:350]


def fake_sentence() -> str:
    """Generate a concise, clinic-friendly note."""
    templates = [
        "Patient reports mild symptoms and needs monitoring.",
        "Routine review completed with advice provided.",
        "Vitals stable and medication updated.",
        "Lab results discussed and next steps explained.",
        "Short-term follow-up recommended.",
    ]
    return random.choice(templates)


def generate_treatments(connection: sqlite3.Connection, appointment_ids: Sequence[int]) -> None:
    """Insert 350 treatments linked to completed appointments."""
    cursor = connection.cursor()
    treatment_rows = []
    sampled_appointments = random.sample(list(appointment_ids), 350)

    for appointment_id in sampled_appointments:
        treatment_rows.append(
            (
                appointment_id,
                random.choice(TREATMENT_NAMES),
                round(random.uniform(50, 5000), 2),
                random.randint(15, 120),
            )
        )

    _safe_insert_many(
        cursor,
        """
        INSERT INTO treatments (
            appointment_id,
            treatment_name,
            cost,
            duration_minutes
        ) VALUES (?, ?, ?, ?)
        """,
        treatment_rows,
    )
    connection.commit()


def generate_invoices(connection: sqlite3.Connection, patient_ids: Sequence[int]) -> None:
    """Insert 300 invoices with mixed payment statuses."""
    cursor = connection.cursor()
    invoice_rows = []

    for _ in range(300):
        patient_id = random.choice(list(patient_ids))
        invoice_date = _random_date_within_last_year()
        total_amount = round(random.uniform(250, 25000), 2)
        status = _choice_with_weights(INVOICE_STATUSES)

        if status == "Paid":
            paid_amount = total_amount
        elif status == "Pending":
            paid_amount = round(total_amount * random.uniform(0.0, 0.45), 2)
        else:
            paid_amount = round(total_amount * random.uniform(0.0, 0.2), 2)

        invoice_rows.append(
            (
                patient_id,
                invoice_date.isoformat(sep=" ", timespec="seconds"),
                total_amount,
                paid_amount,
                status,
            )
        )

    _safe_insert_many(
        cursor,
        """
        INSERT INTO invoices (
            patient_id,
            invoice_date,
            total_amount,
            paid_amount,
            status
        ) VALUES (?, ?, ?, ?, ?)
        """,
        invoice_rows,
    )
    connection.commit()


def create_database(db_path: Path | str = DB_PATH) -> Path:
    """Create the clinic database and populate it with dummy data."""
    random.seed(RANDOM_SEED)
    fake = Faker("en_IN")
    fake.seed_instance(RANDOM_SEED)

    path = Path(db_path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    try:
        create_schema(connection)
        doctor_ids = generate_doctors(connection, fake)
        patient_ids = generate_patients(connection, fake)
        appointment_ids = generate_appointments(connection, patient_ids, doctor_ids)
        generate_treatments(connection, appointment_ids)
        generate_invoices(connection, patient_ids)
    finally:
        connection.close()

    print("Created 200 patients, 15 doctors, 500 appointments, 350 treatments, 300 invoices")
    return path


def main() -> None:
    """CLI entry point."""
    create_database(DB_PATH)


if __name__ == "__main__":
    main()
