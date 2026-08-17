import sqlite3
from datetime import datetime
from pathlib import Path


# SQLite database stored in the project root
DB_PATH = Path(__file__).resolve().parent.parent / "deskgemini.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_database():
    """Create the appointments table if it doesn't exist."""

    connection = get_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            customer_phone TEXT,
            customer_email TEXT,
            service TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            status TEXT DEFAULT 'confirmed',
            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def check_availability(
    appointment_date: str,
    appointment_time: str
) -> dict:
    """Check whether a requested appointment slot is available."""

    try:
        requested = datetime.strptime(
            f"{appointment_date} {appointment_time}",
            "%Y-%m-%d %H:%M"
        )
    except ValueError:
        return {
            "available": False,
            "message": (
                "Invalid date or time. "
                "Use YYYY-MM-DD and HH:MM."
            )
        }

    # Business hours: 09:00 - 17:00
    if requested.hour < 9 or requested.hour >= 17:
        return {
            "available": False,
            "message": (
                "Appointments are available "
                "between 09:00 and 17:00."
            )
        }

    connection = get_connection()

    existing = connection.execute(
        """
        SELECT id
        FROM appointments
        WHERE appointment_date = ?
        AND appointment_time = ?
        AND status = 'confirmed'
        """,
        (
            appointment_date,
            appointment_time
        )
    ).fetchone()

    connection.close()

    if existing:
        return {
            "available": False,
            "date": appointment_date,
            "time": appointment_time,
            "message": (
                f"{appointment_date} at "
                f"{appointment_time} is already booked."
            )
        }

    return {
        "available": True,
        "date": appointment_date,
        "time": appointment_time,
        "message": (
            f"{appointment_date} at "
            f"{appointment_time} is available."
        )
    }


def book_appointment(
    customer_name: str,
    customer_phone: str,
    customer_email: str,
    service: str,
    appointment_date: str,
    appointment_time: str
) -> dict:
    """Create a confirmed appointment."""

    # Check availability before booking
    availability = check_availability(
        appointment_date,
        appointment_time
    )

    if not availability["available"]:
        return {
            "success": False,
            "message": availability["message"]
        }

    connection = get_connection()

    cursor = connection.execute(
        """
        INSERT INTO appointments (
            customer_name,
            customer_phone,
            customer_email,
            service,
            appointment_date,
            appointment_time,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            customer_name,
            customer_phone,
            customer_email,
            service,
            appointment_date,
            appointment_time,
            "confirmed",
            datetime.now().isoformat()
        )
    )

    appointment_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return {
        "success": True,
        "appointment_id": appointment_id,
        "customer_name": customer_name,
        "service": service,
        "date": appointment_date,
        "time": appointment_time,
        "status": "confirmed"
    }


def list_appointments():
    """Return all appointments."""

    connection = get_connection()

    appointments = connection.execute(
        """
        SELECT *
        FROM appointments
        ORDER BY appointment_date, appointment_time
        """
    ).fetchall()

    connection.close()

    return [
        dict(appointment)
        for appointment in appointments
    ]