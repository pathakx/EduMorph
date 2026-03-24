import psycopg2
import json
import uuid
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

def seed():
    if not DATABASE_URL:
        print("❌ DATABASE_URL not found in .env")
        return

    print("Connecting to Neon PostgreSQL...")
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()

        # 1. Create Extensions if needed
        cur.execute("CREATE EXTENSION IF NOT EXISTS \"pgcrypto\";")

        # 2. Add sample students
        # Use fixed IDs for reproducibility if possible, or just generate once
        students = [
            ("Aarav Shah", "student"),
            ("Priya Sharma", "student"),
            ("Vikram Singh", "student"),
            ("Zoya Khan", "student")
        ]
        
        student_ids = []
        for name, role in students:
            # Check if user exists
            cur.execute("SELECT id FROM users WHERE name = %s", (name,))
            row = cur.fetchone()
            if row:
                sid = row[0]
                print(f"Found existing user: {name} ({sid})")
            else:
                sid = str(uuid.uuid4())
                cur.execute("INSERT INTO users (id, name, role) VALUES (%s, %s, %s)", (sid, name, role))
                print(f"Created new user: {name} ({sid})")
            student_ids.append(sid)

        aarav_id = student_ids[0]

        # 3. Clear old mock activity for a clean look (optional, but good for demo)
        cur.execute("DELETE FROM quiz_attempts WHERE user_id = ANY(%s::uuid[])", (student_ids,))
        cur.execute("DELETE FROM concept_mastery WHERE user_id = ANY(%s::uuid[])", (student_ids,))
        cur.execute("DELETE FROM engagement_events WHERE user_id = ANY(%s::uuid[])", (student_ids,))
        cur.execute("DELETE FROM teacher_alerts")

        # 4. Add Quiz Attempts & Mastery for all students to populate Heatmap
        topics = [
            ("Newton's Laws", 85, 45, 90),
            ("Kinetic Friction", 40, 60, 30),
            ("Thermodynamics", 92, 75, 55),
            ("Optics", 70, 80, 40),
            ("Waves", 55, 30, 85)
        ]

        for topic, s1, s2, s3 in topics:
            scores = [s1, s2, s3, (s1+s2)//2]
            for i, score in enumerate(scores):
                if i >= len(student_ids): continue
                sid = student_ids[i]
                
                # Add attempt
                cur.execute("""
                    INSERT INTO quiz_attempts (user_id, quiz_id, topic, score, total_questions, incorrect_concepts, strong_areas, weak_areas, taken_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    sid, f"q_{uuid.uuid4().hex[:6]}", topic, score, 10,
                    ["concept_a"] if score < 70 else [], 
                    [topic], [topic] if score < 50 else [],
                    datetime.now() - timedelta(days=2)
                ))
                
                # Add mastery
                cur.execute("""
                    INSERT INTO concept_mastery (user_id, topic, mastery_score, attempts)
                    VALUES (%s, %s, %s, 1)
                """, (sid, topic, float(score)))

        # 5. Add Engagement Events
        for sid in student_ids:
            events = [
                ("chat_question", {"q": "Help me with physics"}),
                ("flashcard_viewed", {"id": "fc1"}),
                ("quiz_completed", {"id": "q1"})
            ]
            for etype, meta in events:
                cur.execute("INSERT INTO engagement_events (user_id, event_type, metadata) VALUES (%s, %s, %s)", (sid, etype, json.dumps(meta)))

        conn.commit()
        print("\n✅ Successfully seeded database with sample student activity!")
        print(f"\n👉 IMPORTANT: Update your .env file with:")
        print(f"DEFAULT_USER_ID={aarav_id}")
        
    except Exception as e:
        if 'conn' in locals(): conn.rollback()
        print(f"❌ Error seeding database: {e}")
    finally:
        if 'cur' in locals(): cur.close()
        if 'conn' in locals(): conn.close()

if __name__ == "__main__":
    seed()
