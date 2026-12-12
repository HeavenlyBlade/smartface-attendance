import sqlite3

conn = sqlite3.connect('database/smartface.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT user_id, date, time_in, time_out, status, confidence 
    FROM attendance 
    WHERE date = date('now') 
    ORDER BY time_in DESC 
    LIMIT 10
""")

rows = cursor.fetchall()

print("user_id | date | time_in | time_out | status | confidence")
print("-" * 80)
for r in rows:
    print(f"{r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]}")

conn.close()
