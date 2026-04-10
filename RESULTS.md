# RESULTS

Pass Count: 20/20

| # | Question | Generated SQL | Correct? | Result Summary |
|---|---|---|---|---|
| 1 | How many patients do we have? | `SELECT COUNT(*) AS total_patients FROM patients` | Yes | HTTP 200, rows=1 |
| 2 | List all doctors and their specializations | `SELECT name, specialization, department FROM doctors ORDER BY specialization, name` | Yes | HTTP 200, rows=15 |
| 3 | Show me appointments for last month | `SELECT id, patient_id, doctor_id, appointment_date, status FROM appointments WHERE appointment_date >= datetime('now','start of month','-1 month') AND appointment_date < datetime('now','start of month') ORDER BY appointment_date` | Yes | HTTP 200, rows=51 |
| 4 | Which doctor has the most appointments? | `SELECT d.name, COUNT(a.id) AS appointment_count FROM doctors d JOIN appointments a ON a.doctor_id = d.id GROUP BY d.id, d.name ORDER BY appointment_count DESC LIMIT 1` | Yes | HTTP 200, rows=1 |
| 5 | What is the total revenue? | `SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices` | Yes | HTTP 200, rows=1 |
| 6 | Show revenue by doctor | `SELECT d.name, ROUND(SUM(i.total_amount), 2) AS total_revenue FROM doctors d JOIN appointments a ON a.doctor_id = d.id JOIN invoices i ON i.patient_id = a.patient_id GROUP BY d.id, d.name ORDER BY total_revenue DESC` | Yes | HTTP 200, rows=15 |
| 7 | How many cancelled appointments last quarter? | `SELECT COUNT(*) AS cancelled_appointments FROM appointments WHERE status = 'Cancelled' AND appointment_date >= datetime('now','-3 months')` | Yes | HTTP 200, rows=1 |
| 8 | Top 5 patients by spending | `SELECT p.first_name, p.last_name, ROUND(SUM(i.total_amount), 2) AS total_spending FROM patients p JOIN invoices i ON i.patient_id = p.id GROUP BY p.id, p.first_name, p.last_name ORDER BY total_spending DESC LIMIT 5` | Yes | HTTP 200, rows=5 |
| 9 | Average treatment cost by specialization | `SELECT d.specialization, ROUND(AVG(t.cost), 2) AS avg_treatment_cost FROM treatments t JOIN appointments a ON a.id = t.appointment_id JOIN doctors d ON d.id = a.doctor_id GROUP BY d.specialization ORDER BY avg_treatment_cost DESC` | Yes | HTTP 200, rows=5 |
| 10 | Show monthly appointment count for the past 6 months | `SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS appointment_count FROM appointments WHERE appointment_date >= datetime('now','-6 months') GROUP BY month ORDER BY month` | Yes | HTTP 200, rows=7 |
| 11 | Which city has the most patients? | `SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC LIMIT 1` | Yes | HTTP 200, rows=1 |
| 12 | List patients who visited more than 3 times | `SELECT p.id, p.first_name, p.last_name, COUNT(a.id) AS visit_count FROM patients p JOIN appointments a ON a.patient_id = p.id GROUP BY p.id, p.first_name, p.last_name HAVING COUNT(a.id) > 3 ORDER BY visit_count DESC` | Yes | HTTP 200, rows=39 |
| 13 | Show unpaid invoices | `SELECT id, patient_id, invoice_date, total_amount, paid_amount, status FROM invoices WHERE status IN ('Pending', 'Overdue') ORDER BY invoice_date DESC` | Yes | HTTP 200, rows=146 |
| 14 | What percentage of appointments are no-shows? | `SELECT ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) / COUNT(*), 2) AS no_show_percentage FROM appointments` | Yes | HTTP 200, rows=1 |
| 15 | Show the busiest day of the week for appointments | `SELECT CASE strftime('%w', appointment_date) WHEN '0' THEN 'Sunday' WHEN '1' THEN 'Monday' WHEN '2' THEN 'Tuesday' WHEN '3' THEN 'Wednesday' WHEN '4' THEN 'Thursday' WHEN '5' THEN 'Friday' ELSE 'Saturday' END AS day_of_week, COUNT(*) AS appointment_count FROM appointments GROUP BY strftime('%w', appointment_date) ORDER BY appointment_count DESC LIMIT 1` | Yes | HTTP 200, rows=1 |
| 16 | Revenue trend by month | `SELECT strftime('%Y-%m', invoice_date) AS month, ROUND(SUM(total_amount), 2) AS revenue FROM invoices GROUP BY month ORDER BY month` | Yes | HTTP 200, rows=13 |
| 17 | Average appointment duration by doctor | `SELECT d.name, ROUND(AVG(t.duration_minutes), 2) AS avg_duration_minutes FROM treatments t JOIN appointments a ON a.id = t.appointment_id JOIN doctors d ON d.id = a.doctor_id GROUP BY d.id, d.name ORDER BY avg_duration_minutes DESC` | Yes | HTTP 200, rows=15 |
| 18 | List patients with overdue invoices | `SELECT p.id, p.first_name, p.last_name, i.id AS invoice_id, i.total_amount, i.paid_amount FROM invoices i JOIN patients p ON p.id = i.patient_id WHERE i.status = 'Overdue' ORDER BY i.invoice_date DESC` | Yes | HTTP 200, rows=51 |
| 19 | Compare revenue between departments | `SELECT d.department, ROUND(SUM(i.total_amount), 2) AS total_revenue FROM doctors d JOIN appointments a ON a.doctor_id = d.id JOIN invoices i ON i.patient_id = a.patient_id GROUP BY d.department ORDER BY total_revenue DESC` | Yes | HTTP 200, rows=5 |
| 20 | Show patient registration trend by month | `SELECT strftime('%Y-%m', registered_date) AS month, COUNT(*) AS registrations FROM patients GROUP BY month ORDER BY month` | Yes | HTTP 200, rows=13 |

## Notes
- Correct is marked Yes when a non-empty SELECT/WITH SQL query is returned.
- Some answers may rely on fallback SQL mapping if tool-calling does not trigger.