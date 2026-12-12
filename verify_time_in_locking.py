"""
Verify time_in locking behavior in SmartFace attendance system.
Tests that time_in remains unchanged after first scan.
"""
import sqlite3
from datetime import datetime, date

def verify_time_in_locking():
    """
    Verify that the SQL logic correctly locks time_in after first scan.
    This simulates what happens during attendance logging.
    """
    conn = sqlite3.connect('database/smartface.db')
    cursor = conn.cursor()
    
    # Test parameters
    test_user_id = 999999  # Non-existent user ID for testing
    test_date = date.today().isoformat()
    test_scanner = "Test Kiosk"
    
    print("=" * 80)
    print("TIME-IN LOCKING VERIFICATION TEST")
    print("=" * 80)
    
    # Cleanup any previous test data
    cursor.execute("DELETE FROM attendance WHERE user_id = ?", (test_user_id,))
    conn.commit()
    print(f"\n✓ Cleaned up previous test data for user_id={test_user_id}")
    
    # First scan - should INSERT new record
    first_scan_time = "08:00:00"
    sql = (
        "INSERT INTO attendance (user_id, date, time_in, status, confidence, scanner_id) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (user_id, date) DO UPDATE SET "
        "time_out = CASE "
        "  WHEN attendance.time_out IS NULL "
        "       AND (strftime('%s', EXCLUDED.time_in) - strftime('%s', attendance.time_in)) >= 300 "
        "  THEN EXCLUDED.time_in "
        "  ELSE attendance.time_out "
        "END, "
        "confidence = CASE "
        "  WHEN attendance.time_out IS NULL "
        "  THEN EXCLUDED.confidence "
        "  ELSE attendance.confidence "
        "END, "
        "scanner_id = CASE "
        "  WHEN attendance.time_out IS NULL "
        "  THEN EXCLUDED.scanner_id "
        "  ELSE attendance.scanner_id "
        "END"
    )
    
    cursor.execute(sql, (test_user_id, test_date, first_scan_time, "present", 95.5, test_scanner))
    conn.commit()
    
    # Verify first scan
    cursor.execute("SELECT time_in, time_out FROM attendance WHERE user_id = ? AND date = ?", 
                   (test_user_id, test_date))
    row = cursor.fetchone()
    print(f"\n1. FIRST SCAN at {first_scan_time}:")
    print(f"   time_in  = {row[0]}")
    print(f"   time_out = {row[1]}")
    assert row[0] == first_scan_time, "time_in should match first scan"
    assert row[1] is None, "time_out should be NULL after first scan"
    print("   ✓ PASS: time_in set correctly, time_out is NULL")
    
    # Second scan - within 5 minutes (should NOT update time_out)
    second_scan_time = "08:03:00"
    cursor.execute(sql, (test_user_id, test_date, second_scan_time, "present", 96.2, test_scanner))
    conn.commit()
    
    cursor.execute("SELECT time_in, time_out FROM attendance WHERE user_id = ? AND date = ?", 
                   (test_user_id, test_date))
    row = cursor.fetchone()
    print(f"\n2. SECOND SCAN at {second_scan_time} (within 5 min cooldown):")
    print(f"   time_in  = {row[0]}")
    print(f"   time_out = {row[1]}")
    assert row[0] == first_scan_time, "time_in should REMAIN at first scan time"
    assert row[1] is None, "time_out should still be NULL (< 5 min elapsed)"
    print("   ✓ PASS: time_in LOCKED at first scan, time_out still NULL")
    
    # Third scan - after 5 minutes (should update time_out)
    third_scan_time = "08:06:00"
    cursor.execute(sql, (test_user_id, test_date, third_scan_time, "present", 94.8, test_scanner))
    conn.commit()
    
    cursor.execute("SELECT time_in, time_out FROM attendance WHERE user_id = ? AND date = ?", 
                   (test_user_id, test_date))
    row = cursor.fetchone()
    print(f"\n3. THIRD SCAN at {third_scan_time} (after 5 min cooldown):")
    print(f"   time_in  = {row[0]}")
    print(f"   time_out = {row[1]}")
    assert row[0] == first_scan_time, "time_in should STILL be locked at first scan"
    assert row[1] == third_scan_time, "time_out should now be set"
    print("   ✓ PASS: time_in REMAINS locked, time_out now set")
    
    # Fourth scan - after time_out is set (should NOT update anything)
    fourth_scan_time = "08:10:00"
    cursor.execute(sql, (test_user_id, test_date, fourth_scan_time, "present", 93.5, test_scanner))
    conn.commit()
    
    cursor.execute("SELECT time_in, time_out FROM attendance WHERE user_id = ? AND date = ?", 
                   (test_user_id, test_date))
    row = cursor.fetchone()
    print(f"\n4. FOURTH SCAN at {fourth_scan_time} (after time_out set):")
    print(f"   time_in  = {row[0]}")
    print(f"   time_out = {row[1]}")
    assert row[0] == first_scan_time, "time_in should STILL be first scan"
    assert row[1] == third_scan_time, "time_out should REMAIN at third scan (locked)"
    print("   ✓ PASS: Both time_in and time_out are permanently locked")
    
    # Cleanup test data
    cursor.execute("DELETE FROM attendance WHERE user_id = ?", (test_user_id,))
    conn.commit()
    print(f"\n✓ Cleaned up test data")
    
    conn.close()
    
    print("\n" + "=" * 80)
    print("VERIFICATION RESULT: ✓ ALL TESTS PASSED")
    print("=" * 80)
    print("\nCONCLUSION:")
    print("- time_in is correctly LOCKED after first scan")
    print("- time_out sets after 5-minute cooldown")
    print("- Both values become permanent once time_out is set")
    print("\nIf user reports time_in changing, possible causes:")
    print("1. Browser cache showing stale data (needs hard refresh)")
    print("2. Multiple users with same/similar names")
    print("3. Database was reset/cleared between scans")
    print("4. User testing on different dates (each day gets new record)")

if __name__ == "__main__":
    verify_time_in_locking()
