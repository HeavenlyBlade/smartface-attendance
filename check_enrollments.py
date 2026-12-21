from models.db import execute_query

# Check Sample1 enrollments
rows = execute_query(
    "SELECT u.full_name, s.name as schedule_name FROM users u "
    "JOIN user_schedules us ON u.id = us.user_id "
    "JOIN schedules s ON us.schedule_id = s.id "
    "WHERE s.name LIKE '%Sample%'",
    fetchall=True
)

print("Enrollments in Sample schedules:")
for r in (rows or []):
    print(f"  {r['full_name']} -> {r['schedule_name']}")

if not rows:
    print("  (No enrollments found)")
