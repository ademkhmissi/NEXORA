import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from passlib.context import CryptContext
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import (
    Assessment,
    Attendance,
    Establishment,
    Fee,
    Grade,
    Homework,
    Parent,
    ParentStudent,
    Payment,
    Schedule,
    SchoolClass,
    Student,
    Subject,
    Teacher,
    User,
)

# 1. Connexion lel DB (Render PostgreSQL ou Local .env)
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not set! Export it before running seed_demo.py")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

DEMO_PASSWORD = "Password123!"
HASHED_PW = pwd_context.hash(DEMO_PASSWORD)


def get_or_create_user(db, *, establishment_id, full_name, email, role, teacher_id=None, student_id=None, parent_id=None):
    user = db.query(User).filter(User.email == email).first()
    if user:
        user.is_active = True
        user.password_hash = HASHED_PW
        return user
    user = User(
        establishment_id=establishment_id,
        full_name=full_name,
        email=email,
        password_hash=HASHED_PW,
        role=role,
        is_active=True,
        teacher_id=teacher_id,
        student_id=student_id,
        parent_id=parent_id,
    )
    db.add(user)
    db.flush()
    return user


def seed_school(db, school_name: str, slug: str, admin_email: str, admin_name: str):
    est = db.query(Establishment).filter(Establishment.name == school_name).first()
    if not est:
        est = Establishment(
            name=school_name,
            address=f"Avenue Habib Bourguiba, Tunis ({school_name})",
            email=f"contact@{slug}.tn",
            phone="+216 71 000 111",
        )
        db.add(est)
        db.flush()

    # Activer le compte Admin existant (ou le créer)
    get_or_create_user(
        db,
        establishment_id=est.id,
        full_name=admin_name,
        email=admin_email,
        role="admin",
    )

    # Classes
    c1 = SchoolClass(establishment_id=est.id, name="1ère Année Secondaire A", academic_year="2026-2027")
    c2 = SchoolClass(establishment_id=est.id, name="2ème Sciences B", academic_year="2026-2027")
    c3 = SchoolClass(establishment_id=est.id, name="Bac Mathématiques", academic_year="2026-2027")
    db.add_all([c1, c2, c3])
    db.flush()

    # Matières (Subjects)
    sub_math = Subject(establishment_id=est.id, name="Mathématiques")
    sub_phys = Subject(establishment_id=est.id, name="Physique-Chimie")
    sub_info = Subject(establishment_id=est.id, name="Informatique")
    sub_fr = Subject(establishment_id=est.id, name="Français")
    db.add_all([sub_math, sub_phys, sub_info, sub_fr])
    db.flush()

    # Professeurs (Teachers + Users)
    teachers_data = [
        ("Karim", "Ben Ali", f"karim.math@{slug}.tn"),
        ("Sonia", "Trabelsi", f"sonia.phys@{slug}.tn"),
        ("Youssef", "Gharbi", f"youssef.info@{slug}.tn"),
    ]
    teachers = []
    for fn, ln, email in teachers_data:
        t = Teacher(establishment_id=est.id, first_name=fn, last_name=ln, email=email)
        db.add(t)
        db.flush()
        get_or_create_user(
            db,
            establishment_id=est.id,
            full_name=f"{fn} {ln}",
            email=email,
            role="teacher",
            teacher_id=t.id,
        )
        teachers.append(t)

    # Parents & Élèves (Students + Users)
    families = [
        ("Mourad Mansouri", "+216 22 111 222", f"parent.mansouri@{slug}.tn", "Rayen", "Mansouri", date(2010, 4, 12), "Male", c1),
        ("Leila Jaziri", "+216 55 333 444", f"parent.jaziri@{slug}.tn", "Nour", "Jaziri", date(2009, 9, 23), "Female", c2),
        ("Hichem Kefi", "+216 98 555 666", f"parent.kefi@{slug}.tn", "Mehdi", "Kefi", date(2008, 1, 15), "Male", c3),
        ("Amel Dridi", "+216 20 777 888", f"parent.dridi@{slug}.tn", "Salma", "Dridi", date(2008, 11, 3), "Female", c3),
    ]

    students = []
    for p_name, p_phone, p_email, s_fn, s_ln, s_dob, s_gender, s_class in families:
        parent = Parent(establishment_id=est.id, full_name=p_name, phone=p_phone, email=p_email)
        db.add(parent)
        db.flush()
        get_or_create_user(
            db,
            establishment_id=est.id,
            full_name=p_name,
            email=p_email,
            role="parent",
            parent_id=parent.id,
        )

        s_email = f"{s_fn.lower()}.{s_ln.lower()}@{slug}.tn"
        student = Student(
            establishment_id=est.id,
            first_name=s_fn,
            last_name=s_ln,
            birth_date=s_dob,
            gender=s_gender,
            class_id=s_class.id,
        )
        db.add(student)
        db.flush()
        get_or_create_user(
            db,
            establishment_id=est.id,
            full_name=f"{s_fn} {s_ln}",
            email=s_email,
            role="student",
            student_id=student.id,
        )

        db.add(ParentStudent(parent_id=parent.id, student_id=student.id))
        students.append(student)

    # Emploi du temps (Schedules)
    schedules = [
        Schedule(class_id=c1.id, subject_id=sub_math.id, teacher_id=teachers[0].id, day_of_week="Monday", start_time="08:00", end_time="10:00"),
        Schedule(class_id=c2.id, subject_id=sub_phys.id, teacher_id=teachers[1].id, day_of_week="Tuesday", start_time="10:00", end_time="12:00"),
        Schedule(class_id=c3.id, subject_id=sub_info.id, teacher_id=teachers[2].id, day_of_week="Wednesday", start_time="14:00", end_time="16:00"),
        Schedule(class_id=c3.id, subject_id=sub_math.id, teacher_id=teachers[0].id, day_of_week="Thursday", start_time="08:00", end_time="10:00"),
    ]
    db.add_all(schedules)

    # Notes (Grades)
    today = date.today()
    grades = [
        Grade(student_id=students[0].id, subject_id=sub_math.id, teacher_id=teachers[0].id, score=Decimal("16.50"), exam_date=today - timedelta(days=10)),
        Grade(student_id=students[1].id, subject_id=sub_phys.id, teacher_id=teachers[1].id, score=Decimal("14.25"), exam_date=today - timedelta(days=8)),
        Grade(student_id=students[2].id, subject_id=sub_info.id, teacher_id=teachers[2].id, score=Decimal("18.00"), exam_date=today - timedelta(days=5)),
        Grade(student_id=students[3].id, subject_id=sub_math.id, teacher_id=teachers[0].id, score=Decimal("17.75"), exam_date=today - timedelta(days=3)),
    ]
    db.add_all(grades)

    # Présences / Absences (Attendance)
    attendances = [
        Attendance(student_id=students[0].id, attendance_date=today - timedelta(days=2), status="present", justification=None),
        Attendance(student_id=students[1].id, attendance_date=today - timedelta(days=2), status="absent", justification="Certificat médical"),
        Attendance(student_id=students[2].id, attendance_date=today - timedelta(days=1), status="late", justification="Transport"),
        Attendance(student_id=students[3].id, attendance_date=today - timedelta(days=1), status="present", justification=None),
    ]
    db.add_all(attendances)

    # Frais & Paiements (Fees & Payments)
    fee_inscription = Fee(establishment_id=est.id, name="Frais d'inscription 2026-2027", amount=Decimal("350.00"))
    fee_trimestre1 = Fee(establishment_id=est.id, name="1er Trimestre", amount=Decimal("1200.00"))
    db.add_all([fee_inscription, fee_trimestre1])
    db.flush()

    payments = [
        Payment(student_id=students[0].id, fee_id=fee_inscription.id, amount=Decimal("350.00"), payment_date=today - timedelta(days=30), status="paid"),
        Payment(student_id=students[1].id, fee_id=fee_trimestre1.id, amount=Decimal("600.00"), payment_date=today - timedelta(days=15), status="partial"),
        Payment(student_id=students[2].id, fee_id=fee_trimestre1.id, amount=Decimal("1200.00"), payment_date=today - timedelta(days=20), status="paid"),
    ]
    db.add_all(payments)

    # Devoirs (Homeworks)
    now = datetime.now(timezone.utc)
    homeworks = [
        Homework(
            establishment_id=est.id,
            class_id=c3.id,
            subject_id=sub_info.id,
            teacher_id=teachers[2].id,
            title="Série Python : Récursivité & Listes",
            instructions="Compléter les exercices 1 à 4 et déposer le fichier .py avant la deadline.",
            deadline=now + timedelta(days=5),
        ),
        Homework(
            establishment_id=est.id,
            class_id=c1.id,
            subject_id=sub_math.id,
            teacher_id=teachers[0].id,
            title="Devoir Maison N°1 - Équations",
            instructions="Rédiger la solution détaillée sur copie double.",
            deadline=now + timedelta(days=3),
        ),
    ]
    db.add_all(homeworks)

    # Examens / Contrôles (Assessments)
    assessments = [
        Assessment(
            establishment_id=est.id,
            class_id=c3.id,
            subject_id=sub_math.id,
            teacher_id=teachers[0].id,
            title="Devoir de Synthèse N°1",
            assessment_type="exam",
            scheduled_at=now + timedelta(days=7),
            duration_minutes=120,
            description="Nombres complexes et étude de fonctions.",
        ),
        Assessment(
            establishment_id=est.id,
            class_id=c2.id,
            subject_id=sub_phys.id,
            teacher_id=teachers[1].id,
            title="Test Rapide - Optique",
            assessment_type="quiz",
            scheduled_at=now + timedelta(days=4),
            duration_minutes=45,
            description="Lois de Snell-Descartes.",
        ),
    ]
    db.add_all(assessments)


def main():
    db = SessionLocal()
    try:
        seed_school(db, "epi school", "epischool", "ademkhmissi4@gmail.com", "Adem khmissi")
        seed_school(db, "ls4", "ls4", "ademkhmissi333@gmail.com", "Mohamed Tarouch")
        db.commit()
        print("✅ Seed terminé avec succès pour 'epi school' et 'ls4'!")
        print(f"🔑 Mot de passe universel pour tous les comptes de test : {DEMO_PASSWORD}")
    except Exception as e:
        db.rollback()
        print("❌ Erreur pendant le seed :", e)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()