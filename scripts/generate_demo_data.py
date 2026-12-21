"""
scripts/generate_demo_data.py — Demo Data Generator using Faker

Purpose: Generate realistic demo data for testing and demonstrations

Features:
- Generate 50-100 realistic students with proper names, IDs, emails
- Create 5-10 schedules with realistic course names and times
- Generate 30-90 days of attendance history (simulate semester)
- Realistic attendance patterns (85% present, 10% late, 5% absent)
- Varied late arrival times (5-30 minutes)
"""

import os
import sys
from pathlib import Path

# Add project root to sys.path
_PROJECT_ROOT = Path(__file__).parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from faker import Faker
from datetime import datetime, timedelta
import random
from models.db import execute_query

fake = Faker()


def generate_students(count=100):
    """
    Generate realistic student records.
    
    Args:
        count: Number of students to generate (default 100)
    
    Returns:
        List of student dicts with full_name, id_number, email, role
    """
    students = []
    for i in range(count):
        student = {
            'full_name': fake.name(),
            'id_number': f"2024{fake.random_number(digits=5, fix_len=True)}",
            'email': fake.email(),
            'role': 'student'
        }
        students.append(student)
    return students


def generate_schedules(count=10):
    """
    Generate realistic course schedules.
    
    Args:
        count: Number of schedules to generate (default 10)
    
    Returns:
        List of schedule dicts with name, subject_name, day_of_week, start_time, end_time
    """
    courses = [
        'Introduction to Computer Science',
        'Data Structures and Algorithms',
        'Web Development Fundamentals',
        'Database Management Systems',
        'Mobile Application Development',
        'Software Engineering Principles',
        'Operating Systems',
        'Network Security',
        'Artificial Intelligence',
        'Machine Learning Fundamentals',
        'Cloud Computing',
        'Cybersecurity',
        'Human-Computer Interaction',
        'Computer Graphics',
        'Discrete Mathematics'
    ]
    
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    
    schedules = []
    for course_name in random.sample(courses, min(count, len(courses))):
        # Random day and time slot
        day = random.choice(days)
        start_hour = random.randint(8, 15)
        duration = random.choice([2, 3])  # 2 or 3 hour classes
        
        schedule = {
            'name': course_name,
            'subject_name': course_name,
            'day_of_week': day,
            'start_time': f"{start_hour:02d}:00:00",
            'end_time': f"{start_hour + duration:02d}:00:00"
        }
        schedules.append(schedule)
    
    return schedules


def generate_attendance_history(student_ids, schedule_ids, days=60):
    """
    Generate realistic attendance records.
    
    Args:
        student_ids: List of student user IDs
        schedule_ids: List of schedule IDs
        days: Number of days of history to generate (default 60)
    
    Attendance pattern:
        - 85% attendance rate (realistic)
        - Of those present: 80% on-time, 20% late
        - Late arrivals: 5-30 minutes
    """
    start_date = datetime.now() - timedelta(days=days)
    
    attendance_count = 0
    
    for student_id in student_ids:
        for day in range(days):
            current_date = start_date + timedelta(days=day)
            
            # Skip weekends (assuming Monday=0, Sunday=6)
            if current_date.weekday() >= 5:
                continue
            
            # 85% attendance rate (realistic)
            if random.random() < 0.85:
                # 80% present, 20% late (of those attending)
                status = 'late' if random.random() < 0.2 else 'present'
                late_minutes = random.randint(5, 30) if status == 'late' else 0
                
                # Random schedule assignment (simulate student taking multiple classes)
                schedule_id = random.choice(schedule_ids)
                
                # Random time between 7:30 AM and 9:00 AM
                hour = random.randint(7, 8)
                minute = random.randint(0, 59)
                time_in = f"{hour:02d}:{minute:02d}:00"
                
                # Insert attendance
                try:
                    execute_query(
                        "INSERT INTO attendance (user_id, date, time_in, status, late_minutes, schedule_id, confidence) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        params=(student_id, current_date.date(), time_in, status, late_minutes, schedule_id, round(random.uniform(0.85, 0.99), 2)),
                        commit=True
                    )
                    attendance_count += 1
                except Exception as e:
                    # Skip duplicates or errors
                    pass
    
    return attendance_count


def clear_demo_data():
    """Clear existing demo data (users with id > 2, their attendance, etc.)."""
    try:
        # Clear attendance for demo users
        execute_query(
            "DELETE FROM attendance WHERE user_id IN (SELECT id FROM users WHERE role='student' AND id > 2)",
            commit=True
        )
        
        # Clear user schedules for demo users
        execute_query(
            "DELETE FROM user_schedules WHERE user_id IN (SELECT id FROM users WHERE role='student' AND id > 2)",
            commit=True
        )
        
        # Clear demo users (keep id=1 admin, id=2 might be faculty)
        execute_query(
            "DELETE FROM users WHERE role='student' AND id > 2",
            commit=True
        )
        
        print("✅ Existing demo data cleared")
    except Exception as e:
        print(f"⚠️  Warning during cleanup: {e}")


def main():
    print("=" * 60)
    print("🎭 FAKER DEMO DATA GENERATOR")
    print("=" * 60)
    print()
    print("This script generates realistic test data for SmartFace:")
    print("  • 100 students with realistic names, IDs, and emails")
    print("  • ~60 days of attendance history (simulated semester)")
    print("  • 85% attendance rate with realistic late patterns")
    print()
    
    # Confirm clearing existing data
    confirm = input("⚠️  Clear existing demo data first? (yes/no): ").strip().lower()
    if confirm in ['yes', 'y']:
        clear_demo_data()
        print()
    
    # Generate students
    print("📚 Generating students...")
    student_count = int(input("   How many students? (default 100): ").strip() or "100")
    students = generate_students(count=student_count)
    student_ids = []
    
    for student in students:
        try:
            result = execute_query(
                "INSERT INTO users (full_name, id_number, email, role, is_active, consent_given) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                params=(student['full_name'], student['id_number'], student['email'], student['role'], 1, 1),
                commit=True
            )
            if result:
                student_ids.append(result)
        except Exception as e:
            # Skip duplicates
            pass
    
    print(f"✅ Generated {len(student_ids)} students")
    print()
    
    # Use existing schedules from database
    print("📅 Fetching existing schedules...")
    schedules = execute_query("SELECT id FROM schedules WHERE is_active=1", fetchall=True)
    schedule_ids = [s['id'] for s in schedules] if schedules else []
    
    if not schedule_ids:
        print("⚠️  No active schedules found in database!")
        print("   Creating default schedule...")
        
        # Create a default schedule
        result = execute_query(
            "INSERT INTO schedules (name, department, days_of_week, start_time, end_time, "
            "grace_period_mins, is_default, is_active, role) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            params=("Default Student Schedule", "General", "Monday,Tuesday,Wednesday,Thursday,Friday",
                   "08:00:00", "17:00:00", 15, 1, 1, "student"),
            commit=True
        )
        schedule_ids = [result]
    
    print(f"✅ Using {len(schedule_ids)} schedule(s)")
    print()
    
    # Assign students to schedules (random 2-4 classes per student)
    print("🔗 Assigning students to schedules...")
    assignment_count = 0
    for student_id in student_ids:
        num_courses = random.randint(2, min(4, len(schedule_ids)))
        for schedule_id in random.sample(schedule_ids, num_courses):
            try:
                execute_query(
                    "INSERT OR IGNORE INTO user_schedules (user_id, schedule_id) VALUES (?, ?)",
                    params=(student_id, schedule_id),
                    commit=True
                )
                assignment_count += 1
            except Exception:
                pass
    
    print(f"✅ Created {assignment_count} schedule assignments")
    print()
    
    # Generate attendance history
    attendance_days = int(input("📊 Generate how many days of attendance? (default 60): ").strip() or "60")
    print(f"📊 Generating {attendance_days} days of attendance history...")
    print("   (This may take a minute...)")
    
    attendance_count = generate_attendance_history(student_ids, schedule_ids, days=attendance_days)
    
    print(f"✅ Generated {attendance_count} attendance records")
    print()
    
    # Summary
    print("=" * 60)
    print("🎉 DEMO DATA GENERATION COMPLETE!")
    print("=" * 60)
    print()
    print(f"   • {len(student_ids)} students created")
    print(f"   • {len(schedule_ids)} schedule(s) used")
    print(f"   • {assignment_count} schedule assignments")
    print(f"   • {attendance_count} attendance records (~{attendance_days} days)")
    print()
    print("✅ Ready for testing and demonstrations!")
    print()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Operation cancelled by user")
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
