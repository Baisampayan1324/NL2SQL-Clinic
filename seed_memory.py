"""Seed the Vanna DemoAgentMemory with clinic-specific question/SQL pairs."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from vanna.core.tool import ToolContext
from vanna.core.user import User
from vanna.integrations.local.agent_memory import DemoAgentMemory

SEED_PAIRS: list[tuple[str, str]] = [
    (
        "How many patients are registered?",
        "SELECT COUNT(*) AS patient_count FROM patients",
    ),
    (
        "Show me all patients from Mumbai.",
        "SELECT id, first_name, last_name, email, phone FROM patients WHERE city = 'Mumbai' ORDER BY last_name, first_name",
    ),
    (
        "List female patients.",
        "SELECT id, first_name, last_name, gender, city FROM patients WHERE gender = 'Female' ORDER BY registered_date DESC",
    ),
    (
        "Which cities have the most patients?",
        "SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC, city",
    ),
    (
        "How many doctors do we have?",
        "SELECT COUNT(*) AS doctor_count FROM doctors",
    ),
    (
        "List all doctors and their specializations",
        "SELECT name, specialization, department FROM doctors ORDER BY specialization, name",
    ),
    (
        "How many appointments does each doctor have?",
        "SELECT d.name, COUNT(a.id) AS appointment_count FROM doctors d LEFT JOIN appointments a ON a.doctor_id = d.id GROUP BY d.id, d.name ORDER BY appointment_count DESC, d.name",
    ),
    (
        "Who is the busiest doctor?",
        "SELECT d.name, COUNT(a.id) AS appointment_count FROM doctors d JOIN appointments a ON a.doctor_id = d.id GROUP BY d.id, d.name ORDER BY appointment_count DESC LIMIT 1",
    ),
    (
        "How many appointments are completed?",
        "SELECT COUNT(*) AS completed_appointments FROM appointments WHERE status = 'Completed'",
    ),
    (
        "Show appointments scheduled this month.",
        "SELECT id, patient_id, doctor_id, appointment_date, status FROM appointments WHERE strftime('%Y-%m', appointment_date) = strftime('%Y-%m', 'now') ORDER BY appointment_date DESC",
    ),
    (
        "Show appointments from the last 3 months.",
        "SELECT id, patient_id, doctor_id, appointment_date, status FROM appointments WHERE appointment_date >= datetime('now', '-3 months') ORDER BY appointment_date DESC",
    ),
    (
        "What is the total revenue?",
        "SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices",
    ),
    (
        "Show unpaid invoices",
        "SELECT id, patient_id, invoice_date, total_amount, paid_amount, status FROM invoices WHERE status IN ('Pending', 'Overdue') ORDER BY invoice_date DESC",
    ),
    (
        "How much is still unpaid?",
        "SELECT ROUND(SUM(total_amount - paid_amount), 2) AS unpaid_amount FROM invoices WHERE status IN ('Pending', 'Overdue')",
    ),
    (
        "What is the average treatment cost?",
        "SELECT ROUND(AVG(cost), 2) AS average_treatment_cost FROM treatments",
    ),
    (
        "Show the monthly appointment trend for the last 6 months.",
        "SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS appointment_count FROM appointments WHERE appointment_date >= datetime('now', '-6 months') GROUP BY month ORDER BY month",
    ),
    (
        "Show invoice status counts.",
        "SELECT status, COUNT(*) AS invoice_count FROM invoices GROUP BY status ORDER BY invoice_count DESC",
    ),
    (
        "Show monthly patient registration trend",
        "SELECT strftime('%Y-%m', registered_date) AS month, COUNT(*) AS patient_count FROM patients GROUP BY month ORDER BY month",
    ),
    (
        "Top 5 patients by spending",
        "SELECT p.id, p.first_name, p.last_name, ROUND(SUM(i.total_amount), 2) AS total_spending FROM patients p JOIN invoices i ON i.patient_id = p.id GROUP BY p.id, p.first_name, p.last_name ORDER BY total_spending DESC LIMIT 5",
    ),
    (
        "Compare revenue between departments",
        "SELECT d.department, ROUND(SUM(i.total_amount), 2) AS total_revenue FROM doctors d JOIN appointments a ON a.doctor_id = d.id JOIN invoices i ON i.patient_id = a.patient_id GROUP BY d.department ORDER BY total_revenue DESC",
    ),
]


def build_seed_context(memory: DemoAgentMemory) -> ToolContext:
    """Create a minimal tool context for memory seeding."""
    user = User(
        id="clinic_seed_user",
        username="clinic_seed_user",
        email="seed@example.com",
        group_memberships=["user"],
    )
    return ToolContext(
        user=user,
        conversation_id="clinic-seed",
        request_id="clinic-seed-request",
        agent_memory=memory,
        metadata={},
    )


async def seed_demo_agent_memory(memory: DemoAgentMemory | None = None) -> DemoAgentMemory:
    """Populate DemoAgentMemory with clinic Q&A examples."""
    demo_memory = memory or DemoAgentMemory(max_items=1_000)
    context = build_seed_context(demo_memory)

    for question, sql in SEED_PAIRS:
        await demo_memory.save_tool_usage(
            question=question,
            tool_name="run_sql",
            args={"sql": sql},
            context=context,
            success=True,
            metadata={"seeded": True, "source": "seed_memory.py"},
        )

    return demo_memory


async def main() -> None:
    """CLI entry point for seeding and reporting memory size."""
    memory = await seed_demo_agent_memory()
    context = build_seed_context(memory)
    recent = await memory.get_recent_memories(context=context, limit=10_000)
    print(f"Seeded {len(SEED_PAIRS)} question-SQL pairs into DemoAgentMemory")
    print(f"Memory items available: {len(recent)}")


if __name__ == "__main__":
    asyncio.run(main())
