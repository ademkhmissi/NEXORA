from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.orm import Session
import os
from datetime import datetime, timedelta, timezone
import secrets
import html

from app.database import engine, Base, get_db
from app import models  # Import tous les modèles pour enregistrer les tables
from app.schemas import (
    EstablishmentCreate, EstablishmentResponse, EstablishmentUpdate,
    UserCreate, UserResponse, UserUpdate,
    StudentCreate, StudentResponse,
    TeacherCreate, TeacherResponse,
    SchoolClassCreate, SchoolClassResponse,
    SubjectCreate, SubjectResponse,
    ParentCreate, ParentResponse, GradeCreate,
    GradeResponse, AttendanceCreate,
    AttendanceResponse, ScheduleCreate,
    ScheduleResponse, FeeCreate,
    FeeResponse, PaymentCreate,
    PaymentResponse, LoginRequest, TokenResponse, ParentStudentCreate,
    ParentStudentResponse,
    HomeworkCreate, HomeworkResponse,
    AssessmentCreate, AssessmentResponse, RegistrationRequestCreate,
    RegistrationRequestResponse,
    RegistrationReject,
    PasswordSetupRequest,
)
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token, generate_password_setup_token,
    hash_password_setup_token,
)
from app.models import (
    Establishment,
    User,
    Student,
    SchoolClass,
    Teacher,
    Subject,
    Parent,
    ParentStudent,
    Grade, Attendance, Schedule, Fee, Payment,
    Homework, Assessment, RegistrationRequest,
    PasswordSetupToken,
)
from app.services.email_service import send_email

from .tenant_guard import (
    resolve_establishment_id,
    assert_same_establishment,
    get_authorized_student_ids,
    assert_teacher_can_manage,
)


def validate_schedule_conflict(
    db: Session,
    class_id: int,
    teacher_id: int | None,
    day_of_week: str | None,
    start_time: str | None,
    end_time: str | None,
    exclude_schedule_id: int | None = None
):
    valid_days = {
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
    }

    if day_of_week not in valid_days:
        raise HTTPException(
            status_code=400,
            detail="Invalid day of week."
        )

    try:
        start = datetime.strptime(start_time, "%H:%M")
        end = datetime.strptime(end_time, "%H:%M")
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Time must use HH:MM format."
        )

    start_minutes = start.hour * 60 + start.minute
    end_minutes = end.hour * 60 + end.minute

    if end_minutes <= start_minutes:
        raise HTTPException(
            status_code=400,
            detail="End time must be after start time."
        )

    if end_minutes - start_minutes < 60:
        raise HTTPException(
            status_code=400,
            detail="A lesson must last at least 1 hour."
        )

    class_item = db.query(SchoolClass).filter(
        SchoolClass.id == class_id
    ).first()

    if class_item is None:
        raise HTTPException(
            status_code=404,
            detail="Class not found."
        )

    if teacher_id is not None:
        teacher = db.query(Teacher).filter(
            Teacher.id == teacher_id,
            Teacher.establishment_id == class_item.establishment_id
        ).first()

        if teacher is None:
            raise HTTPException(
                status_code=404,
                detail="Teacher not found in this establishment."
            )

    query = db.query(Schedule).filter(
        Schedule.day_of_week == day_of_week,
        Schedule.class_id == class_id
    )

    if exclude_schedule_id is not None:
        query = query.filter(Schedule.id != exclude_schedule_id)

    for existing in query.all():
        if not existing.start_time or not existing.end_time:
            continue

        try:
            existing_start = datetime.strptime(existing.start_time, "%H:%M")
            existing_end = datetime.strptime(existing.end_time, "%H:%M")
        except (TypeError, ValueError):
            continue

        existing_start_minutes = existing_start.hour * 60 + existing_start.minute
        existing_end_minutes = existing_end.hour * 60 + existing_end.minute

        overlap = (
            start_minutes < existing_end_minutes
            and end_minutes > existing_start_minutes
        )

        if overlap:
            raise HTTPException(
                status_code=409,
                detail="This class already has a lesson during this time."
            )

    if teacher_id is not None:
        teacher_query = db.query(Schedule).join(
            SchoolClass,
            Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.day_of_week == day_of_week,
            Schedule.teacher_id == teacher_id,
            SchoolClass.establishment_id == class_item.establishment_id
        )

        if exclude_schedule_id is not None:
            teacher_query = teacher_query.filter(
                Schedule.id != exclude_schedule_id
            )

        for existing in teacher_query.all():
            if not existing.start_time or not existing.end_time:
                continue

            try:
                existing_start = datetime.strptime(existing.start_time, "%H:%M")
                existing_end = datetime.strptime(existing.end_time, "%H:%M")
            except (TypeError, ValueError):
                continue

            existing_start_minutes = existing_start.hour * 60 + existing_start.minute
            existing_end_minutes = existing_end.hour * 60 + existing_end.minute

            overlap = (
                start_minutes < existing_end_minutes
                and end_minutes > existing_start_minutes
            )

            if overlap:
                raise HTTPException(
                    status_code=409,
                    detail="This teacher already has a lesson during this time."
                )


security = HTTPBearer()


def get_authenticated_payload(token: HTTPAuthorizationCredentials, db: Session) -> dict:
    """Validate JWT and confirm that its user still exists and is active."""
    payload = decode_access_token(token.credentials)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token.")

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token.")

    current_user = db.query(User).filter(User.id == user_id).first()

    if current_user is None or not current_user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive.")

    if (
        payload.get("role") != current_user.role
        or payload.get("establishment_id") != current_user.establishment_id
    ):
        raise HTTPException(status_code=401, detail="Token permissions are no longer valid. Please log in again.")

    return payload


def get_current_user(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    payload = get_authenticated_payload(token, db)

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token.")

    user = db.query(User).filter(User.id == int(user_id)).first()

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive.")

    return user


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="NEXORA API",
    description="""
    NEXORA — Next Generation Management

    A modern school management platform designed to simplify
    academic administration, student management, teacher management,
    classes, grades, attendance and educational operations.
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

allowed_origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "https://nexora-khaki-eight.vercel.app",
]
_frontend_origin = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
if _frontend_origin and _frontend_origin not in allowed_origins:
    allowed_origins.append(_frontend_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================
# HOME
# =========================

@app.get("/")
def home():
    return {
        "message": "Welcome to NEXORA API!",
        "status": "Running successfully"
    }


# =========================
# HEALTH CHECK
# =========================

@app.get("/health")
def health():
    return {"status": "OK"}


# =========================
# DATABASE CHECK
# =========================

@app.get("/db-check")
def database_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "database": "Connected successfully",
            "status": "OK"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


# =========================
# GET - CURRENT USER PROFILE
# =========================

@app.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


# =========================
# GET - ESTABLISHMENT FORM OPTIONS
# =========================

@app.get("/api/establishments/{establishment_id}/options")
def get_establishment_form_options(
    establishment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Retourne les enseignants, élèves, parents, classes et matières d'un établissement donné
    avec leurs noms réels pour alimenter les listes déroulantes du frontend.
    """
    target_est_id = resolve_establishment_id(
        current_user,
        requested_establishment_id=establishment_id,
        require_for_super_admin=True,
    )

    teachers = (
        db.query(models.Teacher)
        .filter(models.Teacher.establishment_id == target_est_id)
        .all()
    )
    students = (
        db.query(models.Student)
        .filter(models.Student.establishment_id == target_est_id)
        .all()
    )
    parents = (
        db.query(models.Parent)
        .filter(models.Parent.establishment_id == target_est_id)
        .all()
    )
    classes = (
        db.query(models.SchoolClass)
        .filter(models.SchoolClass.establishment_id == target_est_id)
        .all()
    )
    subjects = (
        db.query(models.Subject)
        .filter(models.Subject.establishment_id == target_est_id)
        .all()
    )

    def format_person(obj):
        first = getattr(obj, "first_name", "") or ""
        last = getattr(obj, "last_name", "") or ""
        full = getattr(obj, "full_name", None) or f"{first} {last}".strip() or getattr(obj, "email", f"#{obj.id}")
        return {"id": obj.id, "label": full, "email": getattr(obj, "email", None)}

    return {
        "establishment_id": target_est_id,
        "teachers": [format_person(t) for t in teachers],
        "students": [format_person(s) for s in students],
        "parents": [format_person(p) for p in parents],
        "classes": [
            {
                "id": c.id,
                "label": getattr(c, "name", None) or f"{getattr(c, 'level', '')} {getattr(c, 'section', '')}".strip() or f"Classe #{c.id}",
            }
            for c in classes
        ],
        "subjects": [
            {
                "id": sub.id,
                "label": getattr(sub, "name", f"Matière #{sub.id}"),
                "class_id": getattr(sub, "class_id", None),
                "teacher_id": getattr(sub, "teacher_id", None),
            }
            for sub in subjects
        ],
    }


# =========================
# GET - ALL ESTABLISHMENTS
# =========================

@app.get("/establishments", response_model=list[EstablishmentResponse])
def get_establishments(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view establishments."
        )

    query = db.query(Establishment)

    if current_role == "admin":
        query = query.filter(
            Establishment.id == establishment_id
        )

    return query.all()


# =========================
# GET - ESTABLISHMENT BY ID
# =========================

@app.get(
    "/establishments/{establishment_id}",
    response_model=EstablishmentResponse
)
def get_establishment(
    establishment_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view establishments."
        )

    query = db.query(Establishment).filter(
        Establishment.id == establishment_id
    )

    if current_role == "admin":
        query = query.filter(
            Establishment.id == payload.get("establishment_id")
        )

    establishment = query.first()

    if establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Établissement introuvable."
        )

    return establishment


# =========================
# PUT - UPDATE ESTABLISHMENT
# =========================

@app.put(
    "/establishments/{establishment_id}",
    response_model=EstablishmentResponse
)
def update_establishment(
    establishment_id: int,
    establishment: EstablishmentUpdate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to update establishments."
        )

    if current_role == "admin":
        if establishment_id != payload.get("establishment_id"):
            raise HTTPException(
                status_code=403,
                detail="You cannot update another establishment."
            )

    existing_establishment = db.query(Establishment).filter(
        Establishment.id == establishment_id
    ).first()

    if existing_establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Établissement introuvable."
        )

    existing_establishment.name = establishment.name
    existing_establishment.address = establishment.address
    existing_establishment.email = establishment.email
    existing_establishment.phone = establishment.phone

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Cet email est déjà utilisé par un autre établissement."
        )

    db.refresh(existing_establishment)

    return existing_establishment


# =========================
# POST - CREATE ESTABLISHMENT
# =========================

@app.post(
    "/establishments",
    response_model=EstablishmentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_establishment(
    establishment: EstablishmentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    if payload.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Only super admins can create establishments."
        )

    new_establishment = Establishment(
        name=establishment.name,
        address=establishment.address,
        email=establishment.email,
        phone=establishment.phone
    )

    db.add(new_establishment)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Un établissement avec cet email existe déjà."
        )

    db.refresh(new_establishment)

    return new_establishment


# =========================
# DELETE - ESTABLISHMENT
# =========================

@app.delete("/establishments/{establishment_id}")
def delete_establishment(
    establishment_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    if payload.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Only super admins can delete establishments."
        )

    establishment = db.query(Establishment).filter(
        Establishment.id == establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Établissement introuvable."
        )

    try:
        db.delete(establishment)
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Impossible de supprimer cet établissement car il contient des données liées."
        )

    return {
        "message": "Établissement supprimé avec succès."
    }


# =========================
# LOGIN
# =========================

@app.post("/login", response_model=TokenResponse)
def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == login_data.email
    ).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce compte est désactivé."
        )

    if len(login_data.password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect."
        )

    if not verify_password(
        login_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect."
        )

    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "establishment_id": user.establishment_id,
            "role": user.role
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# =========================
# AUTHENTICATED STUDENT HELPER
# =========================

def get_current_student(payload: dict, db: Session) -> Student:
    if payload.get("role") != "student":
        raise HTTPException(status_code=403, detail="Student access required.")

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token.")

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token.")

    current_user = db.query(User).filter(
        User.id == user_id,
        User.role == "student",
        User.is_active.is_(True)
    ).first()

    if current_user is None or current_user.student_id is None:
        raise HTTPException(
            status_code=403,
            detail="Student account is not linked to a student record."
        )

    student = db.query(Student).filter(
        Student.id == current_user.student_id,
        Student.establishment_id == current_user.establishment_id
    ).first()

    if student is None:
        raise HTTPException(
            status_code=403,
            detail="Linked student record was not found."
        )

    return student


# =========================
# AUTHENTICATED TEACHER HELPER
# =========================

def get_current_teacher(payload: dict, db: Session) -> Teacher:
    if payload.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="Teacher access required.")

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token.")

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token.")

    current_user = db.query(User).filter(
        User.id == user_id,
        User.role == "teacher",
        User.is_active.is_(True)
    ).first()

    if current_user is None or current_user.teacher_id is None:
        raise HTTPException(
            status_code=403,
            detail="Teacher account is not linked to a teacher record."
        )

    teacher = db.query(Teacher).filter(
        Teacher.id == current_user.teacher_id,
        Teacher.establishment_id == current_user.establishment_id
    ).first()

    if teacher is None:
        raise HTTPException(
            status_code=403,
            detail="Linked teacher record was not found."
        )

    return teacher


def get_current_parent(payload: dict, db: Session) -> User:
    if payload.get("role") != "parent":
        raise HTTPException(status_code=403, detail="Parent access required.")

    user_id = payload.get("sub")
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token.")

    user = db.query(User).filter(
        User.id == user_id,
        User.role == "parent",
        User.is_active.is_(True)
    ).first()

    if user is None or user.parent_id is None:
        raise HTTPException(status_code=403, detail="Parent account is not linked to a parent record.")

    parent = db.query(Parent).filter(
        Parent.id == user.parent_id,
        Parent.establishment_id == user.establishment_id
    ).first()
    if parent is None:
        raise HTTPException(status_code=403, detail="Linked parent record was not found in this establishment.")

    return user


# =========================
# POST - CREATE USER
# =========================

@app.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_user(
    user: UserCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    current_role = payload.get("role")
    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to create users.")

    allowed_roles = ["teacher", "student", "parent"]
    if current_role == "super_admin":
        allowed_roles.append("admin")
    if user.role not in allowed_roles:
        raise HTTPException(status_code=403, detail="You cannot assign this role.")

    if current_role == "admin" and user.establishment_id != payload.get("establishment_id"):
        raise HTTPException(status_code=403, detail="You cannot create users for another establishment.")

    establishment = db.query(Establishment).filter(
        Establishment.id == user.establishment_id
    ).first()
    if establishment is None:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    if user.role == "parent":
        if user.parent_id is None:
            raise HTTPException(status_code=400, detail="A parent account must be linked to a parent record.")
        parent = db.query(Parent).filter(
            Parent.id == user.parent_id,
            Parent.establishment_id == user.establishment_id
        ).first()
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent not found in this establishment.")
        if db.query(User).filter(User.parent_id == user.parent_id).first():
            raise HTTPException(status_code=409, detail="This parent is already linked to another user.")
    elif user.parent_id is not None:
        raise HTTPException(status_code=400, detail="Only parent accounts can have a parent_id.")

    if user.role == "student":
        if user.student_id is None:
            raise HTTPException(status_code=400, detail="A student account must be linked to a student record.")
        student = db.query(Student).filter(
            Student.id == user.student_id,
            Student.establishment_id == user.establishment_id
        ).first()
        if student is None:
            raise HTTPException(status_code=404, detail="Student not found in this establishment.")
        if db.query(User).filter(User.student_id == user.student_id).first():
            raise HTTPException(status_code=409, detail="This student is already linked to another user.")
    elif user.student_id is not None:
        raise HTTPException(status_code=400, detail="Only student accounts can have a student_id.")

    if user.role == "teacher":
        if user.teacher_id is None:
            raise HTTPException(status_code=400, detail="A teacher account must be linked to a teacher record.")
        teacher = db.query(Teacher).filter(
            Teacher.id == user.teacher_id,
            Teacher.establishment_id == user.establishment_id
        ).first()
        if teacher is None:
            raise HTTPException(status_code=404, detail="Teacher not found in this establishment.")
        if db.query(User).filter(User.teacher_id == user.teacher_id).first():
            raise HTTPException(status_code=409, detail="This teacher is already linked to another user.")
    elif user.teacher_id is not None:
        raise HTTPException(status_code=400, detail="Only teacher accounts can have a teacher_id.")

    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=409, detail="Cet email est déjà utilisé.")

    if len(user.password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=400,
            detail="Password must not exceed 72 UTF-8 bytes."
        )

    new_user = User(
        establishment_id=user.establishment_id,
        full_name=user.full_name,
        email=user.email,
        password_hash=hash_password(user.password),
        role=user.role,
        parent_id=user.parent_id,
        student_id=user.student_id,
        teacher_id=user.teacher_id,
        is_active=True
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to create user. Check the submitted data.")
    db.refresh(new_user)
    return new_user


@app.get("/users", response_model=list[UserResponse])
def get_users(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view users."
        )

    query = db.query(User)

    if current_role == "admin":
        query = query.filter(
            User.establishment_id == establishment_id
        )

    return query.all()


# =========================
# GET - USER BY ID
# =========================

@app.get("/users/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view users."
        )

    query = db.query(User).filter(User.id == user_id)

    if current_role == "admin":
        query = query.filter(
            User.establishment_id == establishment_id
        )

    user = query.first()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Utilisateur introuvable."
        )

    return user


# =========================
# PUT - UPDATE USER
# =========================

@app.put("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user: UserUpdate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    current_role = payload.get("role")
    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to update users.")

    existing_user = db.query(User).filter(User.id == user_id).first()
    if existing_user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if existing_user.role == "super_admin":
        raise HTTPException(status_code=403, detail="Super admin accounts cannot be modified through this endpoint.")

    if current_role == "admin":
        if existing_user.establishment_id != payload.get("establishment_id"):
            raise HTTPException(status_code=403, detail="You cannot update users from another establishment.")
        if existing_user.role in ["admin", "super_admin"]:
            raise HTTPException(status_code=403, detail="You cannot modify another administrator.")
        if user.role not in ["teacher", "student", "parent"]:
            raise HTTPException(status_code=403, detail="You cannot assign this role.")
    elif user.role == "super_admin":
        raise HTTPException(status_code=403, detail="You cannot assign the super_admin role.")

    target_parent_id = None
    target_student_id = None
    target_teacher_id = None

    if user.role == "parent":
        if user.student_id is not None or user.teacher_id is not None:
            raise HTTPException(status_code=400, detail="Parent accounts cannot have student_id or teacher_id.")
        target_parent_id = user.parent_id if "parent_id" in user.model_fields_set else existing_user.parent_id
        if target_parent_id is None:
            raise HTTPException(status_code=400, detail="A parent account must be linked to a parent record.")
        parent = db.query(Parent).filter(
            Parent.id == target_parent_id,
            Parent.establishment_id == existing_user.establishment_id
        ).first()
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent not found in this establishment.")
        linked_user = db.query(User).filter(
            User.parent_id == target_parent_id, User.id != user_id
        ).first()
        if linked_user:
            raise HTTPException(status_code=409, detail="This parent is already linked to another user.")

    elif user.role == "student":
        if user.parent_id is not None or user.teacher_id is not None:
            raise HTTPException(status_code=400, detail="Student accounts cannot have parent_id or teacher_id.")
        target_student_id = user.student_id if "student_id" in user.model_fields_set else existing_user.student_id
        if target_student_id is None:
            raise HTTPException(status_code=400, detail="A student account must be linked to a student record.")
        student = db.query(Student).filter(
            Student.id == target_student_id,
            Student.establishment_id == existing_user.establishment_id
        ).first()
        if student is None:
            raise HTTPException(status_code=404, detail="Student not found in this establishment.")
        linked_user = db.query(User).filter(
            User.student_id == target_student_id, User.id != user_id
        ).first()
        if linked_user:
            raise HTTPException(status_code=409, detail="This student is already linked to another user.")

    elif user.role == "teacher":
        if user.parent_id is not None or user.student_id is not None:
            raise HTTPException(status_code=400, detail="Teacher accounts cannot have parent_id or student_id.")
        target_teacher_id = user.teacher_id if "teacher_id" in user.model_fields_set else existing_user.teacher_id
        if target_teacher_id is None:
            raise HTTPException(status_code=400, detail="A teacher account must be linked to a teacher record.")
        teacher = db.query(Teacher).filter(
            Teacher.id == target_teacher_id,
            Teacher.establishment_id == existing_user.establishment_id
        ).first()
        if teacher is None:
            raise HTTPException(status_code=404, detail="Teacher not found in this establishment.")
        linked_user = db.query(User).filter(
            User.teacher_id == target_teacher_id, User.id != user_id
        ).first()
        if linked_user:
            raise HTTPException(status_code=409, detail="This teacher is already linked to another user.")

    else:
        if user.parent_id is not None or user.student_id is not None or user.teacher_id is not None:
            raise HTTPException(status_code=400, detail="Administrator accounts cannot be linked to parent, student or teacher records.")

    existing_user.full_name = user.full_name
    existing_user.email = user.email
    existing_user.role = user.role
    existing_user.is_active = user.is_active
    existing_user.parent_id = target_parent_id
    existing_user.student_id = target_student_id
    existing_user.teacher_id = target_teacher_id

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to update user. Check the submitted data.")
    db.refresh(existing_user)
    return existing_user


@app.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to delete users."
        )

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Utilisateur introuvable."
        )

    if user.role == "super_admin":
        raise HTTPException(
            status_code=403,
            detail="You cannot delete a super_admin."
        )

    if current_role == "admin":
        if user.establishment_id != establishment_id:
            raise HTTPException(
                status_code=403,
                detail="You cannot delete users from another establishment."
            )

        if user.role == "admin":
            raise HTTPException(
                status_code=403,
                detail="You cannot delete another administrator."
            )

    try:
        # Nettoyer les tokens de setup mot de passe et références d'audit avant suppression
        db.query(PasswordSetupToken).filter(
            PasswordSetupToken.user_id == user.id
        ).delete(synchronize_session=False)

        db.query(RegistrationRequest).filter(
            RegistrationRequest.reviewed_by_user_id == user.id
        ).update({"reviewed_by_user_id": None}, synchronize_session=False)

        db.delete(user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Impossible de supprimer cet utilisateur car il est lié à d'autres données."
        )

    return {
        "message": "Utilisateur supprimé avec succès."
    }


# =========================
# POST - CREATE STUDENT
# =========================

@app.post(
    "/students",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_student(
    student: StudentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    if payload.get("role") not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    role = payload.get("role")
    establishment_id = student.establishment_id

    if role == "admin" and establishment_id != payload.get("establishment_id"):
        raise HTTPException(status_code=403, detail="Access denied.")

    establishment = db.query(Establishment).filter(
        Establishment.id == establishment_id
    ).first()

    if not establishment:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    if student.class_id is not None:
        school_class = db.query(SchoolClass).filter(
            SchoolClass.id == student.class_id,
            SchoolClass.establishment_id == establishment_id
        ).first()

        if not school_class:
            raise HTTPException(status_code=404, detail="Class not found.")

    new_student = Student(
        establishment_id=establishment_id,
        first_name=student.first_name,
        last_name=student.last_name,
        birth_date=student.birth_date,
        gender=student.gender,
        class_id=student.class_id
    )

    db.add(new_student)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to create student.")

    db.refresh(new_student)
    return new_student


# =========================
# GET - ALL STUDENTS
# =========================

@app.get("/students", response_model=list[StudentResponse])
def get_students(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role == "student":
        return [get_current_student(payload, db)]

    if role == "parent":
        parent_user = get_current_parent(payload, db)
        return db.query(Student).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id
        ).distinct().all()

    if role == "teacher":
        teacher = get_current_teacher(payload, db)
        taught_class_ids = db.query(Schedule.class_id).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()
        return db.query(Student).filter(
            Student.establishment_id == teacher.establishment_id,
            Student.class_id.in_(taught_class_ids)
        ).all()

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to view students.")

    query = db.query(Student)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    return query.all()


@app.get("/students/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    query = db.query(Student).filter(Student.id == student_id)

    if role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Student.id == current_student.id)
    elif role == "parent":
        parent_user = get_current_parent(payload, db)
        query = query.join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id
        )
    elif role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        taught_class_ids = db.query(Schedule.class_id).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()
        query = query.filter(
            Student.establishment_id == teacher.establishment_id,
            Student.class_id.in_(taught_class_ids)
        )
    elif role != "super_admin":
        raise HTTPException(status_code=403, detail="You are not allowed to view this student.")

    student = query.first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    return student


@app.put("/students/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    student: StudentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    if payload.get("role") not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    student_query = db.query(Student).filter(Student.id == student_id)
    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == establishment_id
        )

    existing_student = student_query.first()
    if not existing_student:
        raise HTTPException(status_code=404, detail="Student not found.")

    if student.establishment_id != existing_student.establishment_id:
        raise HTTPException(status_code=403, detail="You cannot move a student to another establishment.")

    if student.class_id is not None:
        school_class = db.query(SchoolClass).filter(
            SchoolClass.id == student.class_id,
            SchoolClass.establishment_id == existing_student.establishment_id
        ).first()

        if not school_class:
            raise HTTPException(status_code=404, detail="Class not found.")

    existing_student.first_name = student.first_name
    existing_student.last_name = student.last_name
    existing_student.birth_date = student.birth_date
    existing_student.gender = student.gender
    existing_student.class_id = student.class_id

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to update student.")

    db.refresh(existing_student)
    return existing_student


# =========================
# DELETE - STUDENT
# =========================

@app.delete("/students/{student_id}")
def delete_student(
    student_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    if payload.get("role") not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    role = payload.get("role")
    student_query = db.query(Student).filter(Student.id == student_id)
    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    student = student_query.first()

    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    try:
        # 1. Détacher le compte utilisateur lié à cet élève (sans supprimer le compte si tu préfères, ou le supprimer)
        db.query(User).filter(User.student_id == student.id).update(
            {"student_id": None}, synchronize_session=False
        )

        # 2. Supprimer les liens parent-élève, notes, présences et paiements/frais
        db.query(ParentStudent).filter(ParentStudent.student_id == student.id).delete(
            synchronize_session=False
        )
        db.query(Grade).filter(Grade.student_id == student.id).delete(
            synchronize_session=False
        )
        db.query(Attendance).filter(Attendance.student_id == student.id).delete(
            synchronize_session=False
        )
        fee_ids = [
            f.id for f in db.query(Fee.id).filter(Fee.student_id == student.id).all()
        ]
        if fee_ids:
            db.query(Payment).filter(Payment.fee_id.in_(fee_ids)).delete(
                synchronize_session=False
            )
            db.query(Fee).filter(Fee.id.in_(fee_ids)).delete(
                synchronize_session=False
            )

        # 3. Supprimer l'élève
        db.delete(student)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete student because it is linked to other data."
        )

    return {"message": "Student deleted successfully"}

# =========================
# POST - CREATE TEACHER
# =========================

@app.post("/teachers", response_model=TeacherResponse, status_code=201)
def create_teacher(
    teacher: TeacherCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to create teachers."
        )

    establishment_id = teacher.establishment_id

    if role == "admin" and establishment_id != current_establishment_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    establishment = db.query(Establishment).filter(
        Establishment.id == establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Establishment not found."
        )

    new_teacher = Teacher(
        establishment_id=establishment_id,
        first_name=teacher.first_name.strip(),
        last_name=teacher.last_name.strip(),
        email=str(teacher.email).strip().lower() if teacher.email else None
    )

    db.add(new_teacher)

    try:
        db.commit()
        db.refresh(new_teacher)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create teacher. Check for duplicate data."
        )

    return new_teacher


# =========================
# GET - ALL TEACHERS
# =========================

@app.get("/teachers", response_model=list[TeacherResponse])
def get_teachers(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in [
        "admin", "super_admin", "parent", "student", "teacher"
    ]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Teacher)

    if role == "super_admin":
        pass

    elif role == "admin":
        query = query.filter(
            Teacher.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        current_teacher = get_current_teacher(payload, db)

        query = query.filter(
            Teacher.id == current_teacher.id,
            Teacher.establishment_id == current_teacher.establishment_id
        )

    elif role == "parent":
        parent_user = get_current_parent(payload, db)

        query = query.join(
            Schedule,
            Schedule.teacher_id == Teacher.id
        ).join(
            SchoolClass,
            Schedule.class_id == SchoolClass.id
        ).join(
            Student,
            Student.class_id == SchoolClass.id
        ).join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id,
            Teacher.establishment_id == parent_user.establishment_id,
            SchoolClass.establishment_id == parent_user.establishment_id
        )

    elif role == "student":
        current_student = get_current_student(payload, db)

        if current_student.class_id is None:
            return []

        query = query.join(
            Schedule,
            Schedule.teacher_id == Teacher.id
        ).filter(
            Schedule.class_id == current_student.class_id,
            Teacher.establishment_id == current_student.establishment_id
        )

    return query.distinct().all()


# =========================
# GET - TEACHER BY ID
# =========================

@app.get("/teachers/{teacher_id}", response_model=TeacherResponse)
def get_teacher(
    teacher_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in [
        "admin", "super_admin", "parent", "student", "teacher"
    ]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Teacher).filter(
        Teacher.id == teacher_id
    )

    if role == "super_admin":
        pass

    elif role == "admin":
        query = query.filter(
            Teacher.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        current_teacher = get_current_teacher(payload, db)

        query = query.filter(
            Teacher.id == current_teacher.id,
            Teacher.establishment_id == current_teacher.establishment_id
        )

    elif role == "parent":
        parent_user = get_current_parent(payload, db)

        query = query.join(
            Schedule,
            Schedule.teacher_id == Teacher.id
        ).join(
            SchoolClass,
            Schedule.class_id == SchoolClass.id
        ).join(
            Student,
            Student.class_id == SchoolClass.id
        ).join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id,
            Teacher.establishment_id == parent_user.establishment_id,
            SchoolClass.establishment_id == parent_user.establishment_id
        )

    elif role == "student":
        current_student = get_current_student(payload, db)

        if current_student.class_id is None:
            raise HTTPException(
                status_code=404,
                detail="Teacher not found."
            )

        query = query.join(
            Schedule,
            Schedule.teacher_id == Teacher.id
        ).filter(
            Schedule.class_id == current_student.class_id,
            Teacher.establishment_id == current_student.establishment_id
        )

    teacher = query.first()

    if teacher is None:
        raise HTTPException(
            status_code=404,
            detail="Teacher not found."
        )

    return teacher


# =========================
# PUT - UPDATE TEACHER
# =========================

@app.put("/teachers/{teacher_id}", response_model=TeacherResponse)
def update_teacher(
    teacher_id: int,
    teacher_data: TeacherCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to update teachers."
        )

    query = db.query(Teacher).filter(
        Teacher.id == teacher_id
    )

    if role == "admin":
        query = query.filter(
            Teacher.establishment_id == current_establishment_id
        )

    existing_teacher = query.first()

    if existing_teacher is None:
        raise HTTPException(
            status_code=404,
            detail="Teacher not found."
        )

    if teacher_data.establishment_id != existing_teacher.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot move teachers to another establishment."
        )

    existing_teacher.first_name = teacher_data.first_name.strip()
    existing_teacher.last_name = teacher_data.last_name.strip()
    existing_teacher.email = str(teacher_data.email).strip().lower() if teacher_data.email else None

    try:
        db.commit()
        db.refresh(existing_teacher)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update teacher. Check for duplicate data."
        )

    return existing_teacher


# =========================
# DELETE - TEACHER
# =========================

@app.delete("/teachers/{teacher_id}")
def delete_teacher(
    teacher_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to delete teachers."
        )

    query = db.query(Teacher).filter(
        Teacher.id == teacher_id
    )

    if role == "admin":
        query = query.filter(
            Teacher.establishment_id == payload.get("establishment_id")
        )

    teacher = query.first()

    if teacher is None:
        raise HTTPException(
            status_code=404,
            detail="Teacher not found."
        )

    db.delete(teacher)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete teacher because it is linked to other data."
        )

    return {
        "message": "Teacher deleted successfully."
    }


# ============================================================
# CLASSES MODULE
# ============================================================

@app.post("/classes", response_model=SchoolClassResponse, status_code=201)
def create_class(
    school_class: SchoolClassCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to create classes.")

    if role == "admin" and school_class.establishment_id != establishment_id:
        raise HTTPException(status_code=403, detail="You cannot create classes for another establishment.")

    establishment = db.query(Establishment).filter(
        Establishment.id == school_class.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    new_class = SchoolClass(
        establishment_id=school_class.establishment_id,
        name=school_class.name.strip(),
        academic_year=school_class.academic_year
    )

    db.add(new_class)

    try:
        db.commit()
        db.refresh(new_class)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to create class. Check for duplicate data.")

    return new_class


@app.get("/classes", response_model=list[SchoolClassResponse])
def get_classes(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            return []

        return db.query(SchoolClass).filter(
            SchoolClass.id == student.class_id,
            SchoolClass.establishment_id == student.establishment_id
        ).all()

    if role == "parent":
        parent = get_current_parent(payload, db)

        return db.query(SchoolClass).join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id,
            SchoolClass.establishment_id == parent.establishment_id
        ).distinct().all()

    if role == "teacher":
        teacher = get_current_teacher(payload, db)

        return db.query(SchoolClass).join(
            Schedule, Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct().all()

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(SchoolClass)

    if role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == establishment_id
        )

    return query.all()


@app.get("/classes/{class_id}", response_model=SchoolClassResponse)
def get_class(
    class_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    query = db.query(SchoolClass).filter(
        SchoolClass.id == class_id
    )

    if role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            raise HTTPException(status_code=404, detail="Class not found.")

        query = query.filter(
            SchoolClass.id == student.class_id,
            SchoolClass.establishment_id == student.establishment_id
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        query = query.join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id,
            SchoolClass.establishment_id == parent.establishment_id
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        query = query.join(
            Schedule, Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        )

    elif role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    elif role != "super_admin":
        raise HTTPException(status_code=403, detail="Access denied.")

    school_class = query.first()

    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found.")

    return school_class


@app.put("/classes/{class_id}", response_model=SchoolClassResponse)
def update_class(
    class_id: int,
    class_data: SchoolClassCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to update classes.")

    query = db.query(SchoolClass).filter(
        SchoolClass.id == class_id
    )

    if role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == establishment_id
        )

    school_class = query.first()

    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found.")

    if class_data.establishment_id != school_class.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot move classes to another establishment."
        )

    school_class.name = class_data.name.strip()
    school_class.academic_year = class_data.academic_year

    try:
        db.commit()
        db.refresh(school_class)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to update class. Check for duplicate data.")

    return school_class


@app.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to delete classes.")

    query = db.query(SchoolClass).filter(
        SchoolClass.id == class_id
    )

    if role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    school_class = query.first()

    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found.")

    try:
        # 1. Détacher les élèves de cette classe sans les supprimer
        db.query(Student).filter(Student.class_id == school_class.id).update(
            {"class_id": None}, synchronize_session=False
        )

        # 2. Supprimer les emplois du temps, devoirs et évaluations liés à la classe
        db.query(Schedule).filter(Schedule.class_id == school_class.id).delete(
            synchronize_session=False
        )
        db.query(Homework).filter(Homework.class_id == school_class.id).delete(
            synchronize_session=False
        )
        db.query(Assessment).filter(Assessment.class_id == school_class.id).delete(
            synchronize_session=False
        )

        # 3. Supprimer la classe
        db.delete(school_class)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete class because it is linked to other data."
        )

    return {"message": "Class deleted successfully."}

# ============================================================
# SUBJECTS MODULE
# ============================================================

@app.post("/subjects", response_model=SubjectResponse, status_code=201)
def create_subject(
    subject: SubjectCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to create subjects.")

    if role == "admin" and subject.establishment_id != establishment_id:
        raise HTTPException(status_code=403, detail="You cannot create subjects for another establishment.")

    establishment = db.query(Establishment).filter(
        Establishment.id == subject.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    new_subject = Subject(
        establishment_id=subject.establishment_id,
        name=subject.name.strip()
    )

    db.add(new_subject)

    try:
        db.commit()
        db.refresh(new_subject)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to create subject. Check for duplicate data.")

    return new_subject


@app.get("/subjects", response_model=list[SubjectResponse])
def get_subjects(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            return []

        return db.query(Subject).join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            SchoolClass, SchoolClass.id == Schedule.class_id
        ).filter(
            Schedule.class_id == student.class_id,
            Subject.establishment_id == student.establishment_id,
            SchoolClass.establishment_id == student.establishment_id
        ).distinct().all()

    if role == "parent":
        parent = get_current_parent(payload, db)

        return db.query(Subject).join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            SchoolClass, SchoolClass.id == Schedule.class_id
        ).join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id,
            SchoolClass.establishment_id == parent.establishment_id,
            Subject.establishment_id == parent.establishment_id
        ).distinct().all()

    if role == "teacher":
        teacher = get_current_teacher(payload, db)

        return db.query(Subject).join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            SchoolClass, SchoolClass.id == Schedule.class_id
        ).filter(
            Schedule.teacher_id == teacher.id,
            Subject.establishment_id == teacher.establishment_id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct().all()

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Subject)

    if role == "admin":
        query = query.filter(
            Subject.establishment_id == establishment_id
        )

    return query.all()


@app.get("/subjects/{subject_id}", response_model=SubjectResponse)
def get_subject(
    subject_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    query = db.query(Subject).filter(
        Subject.id == subject_id
    )

    if role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            raise HTTPException(status_code=404, detail="Subject not found.")

        query = query.join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            SchoolClass, SchoolClass.id == Schedule.class_id
        ).filter(
            Schedule.class_id == student.class_id,
            Subject.establishment_id == student.establishment_id,
            SchoolClass.establishment_id == student.establishment_id
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        query = query.join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            SchoolClass, SchoolClass.id == Schedule.class_id
        ).join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id,
            SchoolClass.establishment_id == parent.establishment_id,
            Subject.establishment_id == parent.establishment_id
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        query = query.join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            SchoolClass, SchoolClass.id == Schedule.class_id
        ).filter(
            Schedule.teacher_id == teacher.id,
            Subject.establishment_id == teacher.establishment_id,
            SchoolClass.establishment_id == teacher.establishment_id
        )

    elif role == "admin":
        query = query.filter(
            Subject.establishment_id == payload.get("establishment_id")
        )

    elif role != "super_admin":
        raise HTTPException(status_code=403, detail="Access denied.")

    subject = query.first()

    if subject is None:
        raise HTTPException(status_code=404, detail="Subject not found.")

    return subject


@app.put("/subjects/{subject_id}", response_model=SubjectResponse)
def update_subject(
    subject_id: int,
    subject_data: SubjectCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to update subjects.")

    query = db.query(Subject).filter(
        Subject.id == subject_id
    )

    if role == "admin":
        query = query.filter(
            Subject.establishment_id == establishment_id
        )

    subject = query.first()

    if subject is None:
        raise HTTPException(status_code=404, detail="Subject not found.")

    if subject_data.establishment_id != subject.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot move subjects to another establishment."
        )

    subject.name = subject_data.name.strip()

    try:
        db.commit()
        db.refresh(subject)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to update subject. Check for duplicate data.")

    return subject


@app.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="You are not allowed to delete subjects.")

    query = db.query(Subject).filter(
        Subject.id == subject_id
    )

    if role == "admin":
        query = query.filter(
            Subject.establishment_id == payload.get("establishment_id")
        )

    subject = query.first()

    if subject is None:
        raise HTTPException(status_code=404, detail="Subject not found.")

    db.delete(subject)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete subject because it is linked to other data."
        )

    return {"message": "Subject deleted successfully."}


# ============================================================
# PARENTS MODULE
# ============================================================

@app.post(
    "/parents",
    response_model=ParentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_parent(
    parent: ParentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")
    establishment_id = payload.get("establishment_id")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    if role == "admin" and parent.establishment_id != establishment_id:
        raise HTTPException(status_code=403, detail="Access denied.")

    establishment = db.query(Establishment).filter(
        Establishment.id == parent.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    new_parent = Parent(**parent.model_dump())

    db.add(new_parent)

    try:
        db.commit()
        db.refresh(new_parent)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create parent. Check the submitted data."
        )

    return new_parent


@app.get("/parents", response_model=list[ParentResponse])
def get_parents(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent)

    if role == "admin":
        query = query.filter(
            Parent.establishment_id == payload.get("establishment_id")
        )

    return query.all()


@app.get("/parents/{parent_id}", response_model=ParentResponse)
def get_parent(
    parent_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent).filter(
        Parent.id == parent_id
    )

    if role == "admin":
        query = query.filter(
            Parent.establishment_id == payload.get("establishment_id")
        )

    parent = query.first()

    if parent is None:
        raise HTTPException(status_code=404, detail="Parent not found.")

    return parent


@app.put("/parents/{parent_id}", response_model=ParentResponse)
def update_parent(
    parent_id: int,
    parent_data: ParentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent).filter(
        Parent.id == parent_id
    )

    if role == "admin":
        query = query.filter(
            Parent.establishment_id == payload.get("establishment_id")
        )

    parent = query.first()

    if parent is None:
        raise HTTPException(status_code=404, detail="Parent not found.")

    if parent_data.establishment_id != parent.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="A parent cannot be moved to another establishment."
        )

    establishment = db.query(Establishment).filter(
        Establishment.id == parent_data.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    for key, value in parent_data.model_dump().items():
        setattr(parent, key, value)

    try:
        db.commit()
        db.refresh(parent)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update parent. Check the submitted data."
        )

    return parent


@app.delete("/parents/{parent_id}")
def delete_parent(
    parent_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent).filter(
        Parent.id == parent_id
    )

    if role == "admin":
        query = query.filter(
            Parent.establishment_id == payload.get("establishment_id")
        )

    parent = query.first()

    if parent is None:
        raise HTTPException(status_code=404, detail="Parent not found.")

    db.delete(parent)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete parent because it is linked to other data."
        )

    return {"message": "Parent deleted successfully."}


# ============================================================
# PARENT-STUDENT MODULE
# ============================================================

@app.post(
    "/parent-students",
    response_model=ParentStudentResponse,
    status_code=status.HTTP_201_CREATED
)
def link_parent_to_student(
    data: ParentStudentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    parent = db.query(Parent).filter(
        Parent.id == data.parent_id
    ).first()

    if parent is None:
        raise HTTPException(status_code=404, detail="Parent not found.")

    student = db.query(Student).filter(
        Student.id == data.student_id
    ).first()

    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    if parent.establishment_id != student.establishment_id:
        raise HTTPException(
            status_code=400,
            detail="Parent and student must belong to the same establishment."
        )

    if role == "admin" and parent.establishment_id != payload.get("establishment_id"):
        raise HTTPException(status_code=403, detail="Access denied.")

    existing_link = db.query(ParentStudent).filter(
        ParentStudent.parent_id == data.parent_id,
        ParentStudent.student_id == data.student_id
    ).first()

    if existing_link:
        raise HTTPException(
            status_code=409,
            detail="This parent is already linked to this student."
        )

    new_link = ParentStudent(
        parent_id=data.parent_id,
        student_id=data.student_id
    )

    db.add(new_link)

    try:
        db.commit()
        db.refresh(new_link)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to link parent and student."
        )

    return new_link


@app.get("/my-children", response_model=list[StudentResponse])
def get_my_children(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    if payload.get("role") != "parent":
        raise HTTPException(status_code=403, detail="Parent access required.")

    parent_user = get_current_parent(payload, db)

    if parent_user is None:
        raise HTTPException(status_code=404, detail="Parent record not found.")

    children = db.query(Student).join(
        ParentStudent,
        ParentStudent.student_id == Student.id
    ).filter(
        ParentStudent.parent_id == parent_user.parent_id,
        Student.establishment_id == parent_user.establishment_id
    ).all()

    return children


# ============================================================
# TEACHER TEACHING-SCOPE HELPERS
# ============================================================

def teacher_teaches_student_subject(
    db: Session,
    teacher: Teacher,
    student: Student,
    subject_id: int
) -> bool:
    if (
        student.class_id is None
        or student.establishment_id != teacher.establishment_id
    ):
        return False

    return db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).join(
        Subject,
        Schedule.subject_id == Subject.id
    ).filter(
        Schedule.teacher_id == teacher.id,
        Schedule.class_id == student.class_id,
        Schedule.subject_id == subject_id,
        SchoolClass.establishment_id == teacher.establishment_id,
        Subject.establishment_id == teacher.establishment_id
    ).first() is not None


def teacher_teaches_student_class(
    db: Session,
    teacher: Teacher,
    student: Student
) -> bool:
    if (
        student.class_id is None
        or student.establishment_id != teacher.establishment_id
    ):
        return False

    return db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).filter(
        Schedule.teacher_id == teacher.id,
        Schedule.class_id == student.class_id,
        SchoolClass.establishment_id == teacher.establishment_id
    ).first() is not None


# ============================================================
# GRADES MODULE
# ============================================================

@app.post("/grades", response_model=GradeResponse)
def create_grade(
    grade: GradeCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    student_query = db.query(Student).filter(
        Student.id == grade.student_id
    )

    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        student_query = student_query.filter(
            Student.establishment_id == teacher.establishment_id
        )

    student = student_query.first()

    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    subject = db.query(Subject).filter(
        Subject.id == grade.subject_id,
        Subject.establishment_id == student.establishment_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    if role == "teacher":
        if not teacher_teaches_student_subject(
            db, teacher, student, grade.subject_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only add grades for students and subjects assigned to you."
            )

        teacher_id = teacher.id

    else:
        teacher_id = grade.teacher_id

        if teacher_id is not None:
            assigned_teacher = db.query(Teacher).filter(
                Teacher.id == teacher_id,
                Teacher.establishment_id == student.establishment_id
            ).first()

            if assigned_teacher is None:
                raise HTTPException(
                    status_code=404,
                    detail="Teacher not found in this establishment."
                )

    new_grade = Grade(
        student_id=grade.student_id,
        subject_id=grade.subject_id,
        teacher_id=teacher_id,
        score=grade.score,
        exam_date=grade.exam_date
    )

    db.add(new_grade)

    try:
        db.commit()
        db.refresh(new_grade)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create grade.")

    return new_grade


@app.get("/grades", response_model=list[GradeResponse])
def get_grades(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Grade).join(
        Student,
        Grade.student_id == Student.id
    ).join(
        Subject,
        Grade.subject_id == Subject.id
    ).filter(
        Student.establishment_id == Subject.establishment_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "parent":
        parent_user = get_current_parent(payload, db)

        if parent_user is None:
            raise HTTPException(status_code=403, detail="Parent account not found.")

        query = query.join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id
        )

    elif role == "student":
        current_student = get_current_student(payload, db)

        query = query.filter(
            Grade.student_id == current_student.id,
            Student.establishment_id == current_student.establishment_id
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        query = query.filter(
            Grade.teacher_id == teacher.id,
            Student.establishment_id == teacher.establishment_id
        )

    return query.all()


@app.get("/grades/{grade_id}", response_model=GradeResponse)
def get_grade(
    grade_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Grade).join(
        Student,
        Grade.student_id == Student.id
    ).join(
        Subject,
        Grade.subject_id == Subject.id
    ).filter(
        Grade.id == grade_id,
        Student.establishment_id == Subject.establishment_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "parent":
        parent_user = get_current_parent(payload, db)

        if parent_user is None:
            raise HTTPException(status_code=403, detail="Parent account not found.")

        query = query.join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id
        )

    elif role == "student":
        current_student = get_current_student(payload, db)

        query = query.filter(
            Grade.student_id == current_student.id,
            Student.establishment_id == current_student.establishment_id
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        query = query.filter(
            Grade.teacher_id == teacher.id,
            Student.establishment_id == teacher.establishment_id
        )

    result = query.first()

    if result is None:
        raise HTTPException(status_code=404, detail="Grade not found.")

    return result


@app.put("/grades/{grade_id}", response_model=GradeResponse)
def update_grade(
    grade_id: int,
    grade_data: GradeCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    query = db.query(Grade).join(
        Student,
        Grade.student_id == Student.id
    ).filter(
        Grade.id == grade_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        query = query.filter(
            Grade.teacher_id == teacher.id,
            Student.establishment_id == teacher.establishment_id
        )

    existing_grade = query.first()

    if existing_grade is None:
        raise HTTPException(status_code=404, detail="Grade not found.")

    if role == "teacher":
        original_student = db.query(Student).filter(
            Student.id == existing_grade.student_id,
            Student.establishment_id == teacher.establishment_id
        ).first()

        if original_student is None or not teacher_teaches_student_subject(
            db,
            teacher,
            original_student,
            existing_grade.subject_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this student's class and subject."
            )

    student_query = db.query(Student).filter(
        Student.id == grade_data.student_id
    )

    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        student_query = student_query.filter(
            Student.establishment_id == teacher.establishment_id
        )

    else:
        original_student = db.query(Student).filter(
            Student.id == existing_grade.student_id
        ).first()

        if original_student is None:
            raise HTTPException(status_code=404, detail="Original student not found.")

        student_query = student_query.filter(
            Student.establishment_id == original_student.establishment_id
        )

    student = student_query.first()

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Student not found in the permitted establishment."
        )

    subject = db.query(Subject).filter(
        Subject.id == grade_data.subject_id,
        Subject.establishment_id == student.establishment_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    if role == "teacher":
        if not teacher_teaches_student_subject(
            db, teacher, student, grade_data.subject_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only update grades for your assigned students and subjects."
            )

        teacher_id = teacher.id

    else:
        teacher_id = grade_data.teacher_id

        if teacher_id is not None:
            assigned_teacher = db.query(Teacher).filter(
                Teacher.id == teacher_id,
                Teacher.establishment_id == student.establishment_id
            ).first()

            if assigned_teacher is None:
                raise HTTPException(
                    status_code=404,
                    detail="Teacher not found in this establishment."
                )

    existing_grade.student_id = student.id
    existing_grade.subject_id = grade_data.subject_id
    existing_grade.teacher_id = teacher_id
    existing_grade.score = grade_data.score
    existing_grade.exam_date = grade_data.exam_date

    try:
        db.commit()
        db.refresh(existing_grade)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update grade.")

    return existing_grade


@app.delete("/grades/{grade_id}")
def delete_grade(
    grade_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    query = db.query(Grade).join(
        Student,
        Grade.student_id == Student.id
    ).join(
        Subject,
        Grade.subject_id == Subject.id
    ).filter(
        Grade.id == grade_id,
        Student.establishment_id == Subject.establishment_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        query = query.filter(
            Grade.teacher_id == teacher.id,
            Student.establishment_id == teacher.establishment_id
        )

    grade = query.first()

    if grade is None:
        raise HTTPException(status_code=404, detail="Grade not found.")

    if role == "teacher":
        grade_student = db.query(Student).filter(
            Student.id == grade.student_id,
            Student.establishment_id == teacher.establishment_id
        ).first()

        if grade_student is None or not teacher_teaches_student_subject(
            db,
            teacher,
            grade_student,
            grade.subject_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this student's class and subject."
            )

    db.delete(grade)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete grade.")

    return {"message": "Grade deleted successfully."}


# ============================================================
# ATTENDANCE MODULE
# ============================================================

@app.post("/attendance", response_model=AttendanceResponse, status_code=201)
def create_attendance(
    attendance: AttendanceCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    student_query = db.query(Student).filter(
        Student.id == attendance.student_id
    )

    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )
    elif role == "teacher":
        student_query = student_query.filter(
            Student.establishment_id == teacher.establishment_id
        )

    student = student_query.first()

    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    if role == "teacher" and not teacher_teaches_student_class(
        db, teacher, student
    ):
        raise HTTPException(
            status_code=403,
            detail="You can only record attendance for students in your assigned classes."
        )

    new_attendance = Attendance(
        student_id=student.id,
        attendance_date=attendance.attendance_date,
        status=attendance.status,
        justification=attendance.justification
    )

    db.add(new_attendance)

    try:
        db.commit()
        db.refresh(new_attendance)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create attendance.")

    return new_attendance


@app.get("/attendance", response_model=list[AttendanceResponse])
def get_attendance(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Attendance).join(
        Student,
        Attendance.student_id == Student.id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        if parent is None:
            raise HTTPException(status_code=403, detail="Parent account not linked.")

        query = query.join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id
        )

    elif role == "student":
        current_student = get_current_student(payload, db)

        query = query.filter(
            Attendance.student_id == current_student.id,
            Student.establishment_id == current_student.establishment_id
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        taught_class_ids = db.query(
            Schedule.class_id
        ).join(
            SchoolClass,
            Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()

        query = query.filter(
            Student.class_id.in_(taught_class_ids),
            Student.establishment_id == teacher.establishment_id
        )

    return query.all()


@app.get("/attendance/{attendance_id}", response_model=AttendanceResponse)
def get_attendance_by_id(
    attendance_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Attendance).join(
        Student,
        Attendance.student_id == Student.id
    ).filter(
        Attendance.id == attendance_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        if parent is None:
            raise HTTPException(status_code=403, detail="Parent account not linked.")

        query = query.join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id
        )

    elif role == "student":
        current_student = get_current_student(payload, db)

        query = query.filter(
            Attendance.student_id == current_student.id,
            Student.establishment_id == current_student.establishment_id
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        taught_class_ids = db.query(
            Schedule.class_id
        ).join(
            SchoolClass,
            Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()

        query = query.filter(
            Student.class_id.in_(taught_class_ids),
            Student.establishment_id == teacher.establishment_id
        )

    result = query.first()

    if result is None:
        raise HTTPException(status_code=404, detail="Attendance not found.")

    return result


@app.put("/attendance/{attendance_id}", response_model=AttendanceResponse)
def update_attendance(
    attendance_id: int,
    attendance_data: AttendanceCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    attendance_query = db.query(Attendance).join(
        Student,
        Attendance.student_id == Student.id
    ).filter(
        Attendance.id == attendance_id
    )

    if role == "admin":
        attendance_query = attendance_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        attendance_query = attendance_query.filter(
            Student.establishment_id == teacher.establishment_id
        )

    existing_attendance = attendance_query.first()

    if existing_attendance is None:
        raise HTTPException(status_code=404, detail="Attendance not found.")

    original_student = db.query(Student).filter(
        Student.id == existing_attendance.student_id
    ).first()

    if original_student is None:
        raise HTTPException(status_code=404, detail="Original student not found.")

    if role == "teacher":
        if not teacher_teaches_student_class(db, teacher, original_student):
            raise HTTPException(
                status_code=403,
                detail="You cannot update attendance outside your assigned classes."
            )

    student_query = db.query(Student).filter(
        Student.id == attendance_data.student_id
    )

    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == original_student.establishment_id
        )

    elif role == "teacher":
        student_query = student_query.filter(
            Student.establishment_id == teacher.establishment_id
        )

    else:
        student_query = student_query.filter(
            Student.establishment_id == original_student.establishment_id
        )

    student = student_query.first()

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Student not found in the permitted establishment."
        )

    if role == "teacher":
        if not teacher_teaches_student_class(db, teacher, student):
            raise HTTPException(
                status_code=403,
                detail="You can only record attendance for students in your assigned classes."
            )

    existing_attendance.student_id = student.id
    existing_attendance.attendance_date = attendance_data.attendance_date
    existing_attendance.status = attendance_data.status
    existing_attendance.justification = attendance_data.justification

    try:
        db.commit()
        db.refresh(existing_attendance)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update attendance.")

    return existing_attendance


@app.delete("/attendance/{attendance_id}")
def delete_attendance(
    attendance_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Attendance).join(
        Student,
        Attendance.student_id == Student.id
    ).filter(
        Attendance.id == attendance_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        taught_class_ids = db.query(
            Schedule.class_id
        ).join(
            SchoolClass,
            Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()

        query = query.filter(
            Student.establishment_id == teacher.establishment_id,
            Student.class_id.in_(taught_class_ids)
        )

    attendance = query.first()

    if attendance is None:
        raise HTTPException(status_code=404, detail="Attendance not found.")

    if role == "teacher":
        student = db.query(Student).filter(
            Student.id == attendance.student_id,
            Student.establishment_id == teacher.establishment_id
        ).first()

        if student is None or not teacher_teaches_student_class(
            db, teacher, student
        ):
            raise HTTPException(
                status_code=403,
                detail="You cannot delete attendance outside your assigned classes."
            )

    db.delete(attendance)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete attendance.")

    return {"message": "Attendance deleted successfully."}


# ============================================================
# SCHEDULES MODULE
# ============================================================

@app.post("/schedules", response_model=ScheduleResponse, status_code=201)
def create_schedule(
    schedule: ScheduleCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    class_query = db.query(SchoolClass).filter(
        SchoolClass.id == schedule.class_id
    )

    if role == "admin":
        class_query = class_query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    class_item = class_query.first()

    if class_item is None:
        raise HTTPException(status_code=404, detail="Class not found.")

    target_establishment_id = class_item.establishment_id

    subject = db.query(Subject).filter(
        Subject.id == schedule.subject_id,
        Subject.establishment_id == target_establishment_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    if schedule.teacher_id is not None:
        teacher = db.query(Teacher).filter(
            Teacher.id == schedule.teacher_id,
            Teacher.establishment_id == target_establishment_id
        ).first()

        if teacher is None:
            raise HTTPException(
                status_code=404,
                detail="Teacher not found in this establishment."
            )

    validate_schedule_conflict(
        db=db,
        class_id=schedule.class_id,
        teacher_id=schedule.teacher_id,
        day_of_week=schedule.day_of_week,
        start_time=schedule.start_time,
        end_time=schedule.end_time
    )

    new_schedule = Schedule(**schedule.model_dump())

    db.add(new_schedule)

    try:
        db.commit()
        db.refresh(new_schedule)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create schedule.")

    return new_schedule


@app.get("/schedules", response_model=list[ScheduleResponse])
def get_schedules(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).join(
        Subject,
        Schedule.subject_id == Subject.id
    ).filter(
        Subject.establishment_id == SchoolClass.establishment_id
    )

    if role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        query = query.filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        if parent is None:
            raise HTTPException(status_code=403, detail="Parent account not linked.")

        query = query.join(
            Student,
            Student.class_id == SchoolClass.id
        ).join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id,
            SchoolClass.establishment_id == parent.establishment_id
        )

    elif role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            return []

        query = query.filter(
            Schedule.class_id == student.class_id,
            SchoolClass.establishment_id == student.establishment_id
        )

    return query.distinct().all()


@app.get("/schedules/{schedule_id}", response_model=ScheduleResponse)
def get_schedule(
    schedule_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).join(
        Subject,
        Schedule.subject_id == Subject.id
    ).filter(
        Schedule.id == schedule_id,
        Subject.establishment_id == SchoolClass.establishment_id
    )

    if role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)

        query = query.filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        if parent is None:
            raise HTTPException(status_code=403, detail="Parent account not linked.")

        query = query.join(
            Student,
            Student.class_id == SchoolClass.id
        ).join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id,
            SchoolClass.establishment_id == parent.establishment_id
        )

    elif role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            raise HTTPException(status_code=404, detail="Schedule not found.")

        query = query.filter(
            Schedule.class_id == student.class_id,
            SchoolClass.establishment_id == student.establishment_id
        )

    schedule = query.first()

    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    return schedule


@app.put("/schedules/{schedule_id}", response_model=ScheduleResponse)
def update_schedule(
    schedule_id: int,
    schedule_data: ScheduleCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    schedule_query = db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).filter(
        Schedule.id == schedule_id
    )

    if role == "admin":
        schedule_query = schedule_query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    existing_schedule = schedule_query.first()

    if existing_schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    original_class = db.query(SchoolClass).filter(
        SchoolClass.id == existing_schedule.class_id
    ).first()

    if original_class is None:
        raise HTTPException(status_code=404, detail="Original class not found.")

    target_establishment_id = original_class.establishment_id

    class_item = db.query(SchoolClass).filter(
        SchoolClass.id == schedule_data.class_id,
        SchoolClass.establishment_id == target_establishment_id
    ).first()

    if class_item is None:
        raise HTTPException(
            status_code=404,
            detail="Class not found in the same establishment."
        )

    subject = db.query(Subject).filter(
        Subject.id == schedule_data.subject_id,
        Subject.establishment_id == target_establishment_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    if schedule_data.teacher_id is not None:
        teacher = db.query(Teacher).filter(
            Teacher.id == schedule_data.teacher_id,
            Teacher.establishment_id == target_establishment_id
        ).first()

        if teacher is None:
            raise HTTPException(
                status_code=404,
                detail="Teacher not found in this establishment."
            )

    validate_schedule_conflict(
        db=db,
        class_id=schedule_data.class_id,
        teacher_id=schedule_data.teacher_id,
        day_of_week=schedule_data.day_of_week,
        start_time=schedule_data.start_time,
        end_time=schedule_data.end_time,
        exclude_schedule_id=schedule_id
    )

    for key, value in schedule_data.model_dump().items():
        setattr(existing_schedule, key, value)

    try:
        db.commit()
        db.refresh(existing_schedule)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update schedule.")

    return existing_schedule


@app.delete("/schedules/{schedule_id}")
def delete_schedule(
    schedule_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).filter(
        Schedule.id == schedule_id
    )

    if role == "admin":
        query = query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    schedule = query.first()

    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    db.delete(schedule)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete schedule.")

    return {"message": "Schedule deleted successfully."}


# ============================================================
# FEES
# ============================================================

@app.post("/fees", response_model=FeeResponse, status_code=201)
def create_fee(
    fee: FeeCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    establishment_id = fee.establishment_id

    if role == "admin" and establishment_id != payload.get("establishment_id"):
        raise HTTPException(status_code=403, detail="Access denied to this establishment.")

    establishment = db.query(Establishment).filter(
        Establishment.id == establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(status_code=404, detail="Establishment not found.")

    new_fee = Fee(**fee.model_dump())

    db.add(new_fee)

    try:
        db.commit()
        db.refresh(new_fee)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create fee.")

    return new_fee


@app.get("/fees", response_model=list[FeeResponse])
def get_fees(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee)

    if role == "admin":
        query = query.filter(
            Fee.establishment_id == payload.get("establishment_id")
        )

    return query.all()


@app.get("/fees/{fee_id}", response_model=FeeResponse)
def get_fee(
    fee_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee).filter(Fee.id == fee_id)

    if role == "admin":
        query = query.filter(
            Fee.establishment_id == payload.get("establishment_id")
        )

    fee = query.first()

    if fee is None:
        raise HTTPException(status_code=404, detail="Fee not found.")

    return fee


@app.put("/fees/{fee_id}", response_model=FeeResponse)
def update_fee(
    fee_id: int,
    fee_data: FeeCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee).filter(Fee.id == fee_id)

    if role == "admin":
        query = query.filter(
            Fee.establishment_id == payload.get("establishment_id")
        )

    fee = query.first()

    if fee is None:
        raise HTTPException(status_code=404, detail="Fee not found.")

    if fee_data.establishment_id != fee.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="Cannot move a fee to another establishment."
        )

    for key, value in fee_data.model_dump().items():
        setattr(fee, key, value)

    try:
        db.commit()
        db.refresh(fee)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update fee.")

    return fee


@app.delete("/fees/{fee_id}")
def delete_fee(
    fee_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee).filter(Fee.id == fee_id)

    if role == "admin":
        query = query.filter(
            Fee.establishment_id == payload.get("establishment_id")
        )

    fee = query.first()

    if fee is None:
        raise HTTPException(status_code=404, detail="Fee not found.")

    db.delete(fee)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete fee.")

    return {"message": "Fee deleted successfully."}


# ============================================================
# PAYMENTS
# ============================================================

@app.post("/payments", response_model=PaymentResponse, status_code=201)
def create_payment(
    payment: PaymentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    student_query = db.query(Student).filter(
        Student.id == payment.student_id
    )

    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    student = student_query.first()

    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    fee = db.query(Fee).filter(
        Fee.id == payment.fee_id,
        Fee.establishment_id == student.establishment_id
    ).first()

    if fee is None:
        raise HTTPException(
            status_code=404,
            detail="Fee not found in this establishment."
        )

    new_payment = Payment(**payment.model_dump())

    db.add(new_payment)

    try:
        db.commit()
        db.refresh(new_payment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create payment.")

    return new_payment


@app.get("/payments", response_model=list[PaymentResponse])
def get_payments(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Payment).join(
        Student,
        Payment.student_id == Student.id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        if parent is None:
            raise HTTPException(status_code=403, detail="Parent account not linked.")

        query = query.join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id
        )

    elif role == "student":
        student = get_current_student(payload, db)

        query = query.filter(
            Payment.student_id == student.id,
            Student.establishment_id == student.establishment_id
        )

    return query.all()


@app.get("/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Payment).join(
        Student,
        Payment.student_id == Student.id
    ).filter(
        Payment.id == payment_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    elif role == "parent":
        parent = get_current_parent(payload, db)

        if parent is None:
            raise HTTPException(status_code=403, detail="Parent account not linked.")

        query = query.join(
            ParentStudent,
            ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent.parent_id,
            Student.establishment_id == parent.establishment_id
        )

    elif role == "student":
        student = get_current_student(payload, db)

        query = query.filter(
            Payment.student_id == student.id,
            Student.establishment_id == student.establishment_id
        )

    payment = query.first()

    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found.")

    return payment


@app.put("/payments/{payment_id}", response_model=PaymentResponse)
def update_payment(
    payment_id: int,
    payment_data: PaymentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    payment_query = db.query(Payment).join(
        Student,
        Payment.student_id == Student.id
    ).filter(
        Payment.id == payment_id
    )

    if role == "admin":
        payment_query = payment_query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    existing_payment = payment_query.first()

    if existing_payment is None:
        raise HTTPException(status_code=404, detail="Payment not found.")

    original_student = db.query(Student).filter(
        Student.id == existing_payment.student_id
    ).first()

    if original_student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    target_establishment_id = original_student.establishment_id

    student = db.query(Student).filter(
        Student.id == payment_data.student_id,
        Student.establishment_id == target_establishment_id
    ).first()

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Student not found in the same establishment."
        )

    fee = db.query(Fee).filter(
        Fee.id == payment_data.fee_id,
        Fee.establishment_id == target_establishment_id
    ).first()

    if fee is None:
        raise HTTPException(
            status_code=404,
            detail="Fee not found in this establishment."
        )

    for key, value in payment_data.model_dump().items():
        setattr(existing_payment, key, value)

    try:
        db.commit()
        db.refresh(existing_payment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update payment.")

    return existing_payment


@app.delete("/payments/{payment_id}")
def delete_payment(
    payment_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Payment).join(
        Student,
        Payment.student_id == Student.id
    ).filter(
        Payment.id == payment_id
    )

    if role == "admin":
        query = query.filter(
            Student.establishment_id == payload.get("establishment_id")
        )

    payment = query.first()

    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found.")

    db.delete(payment)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete payment.")

    return {"message": "Payment deleted successfully."}


# ============================================================
# HOMEWORKS, ASSESSMENTS, CALENDAR & SCHOOL REGISTRATION
# ============================================================

def _homework_class_query(payload: dict, db: Session):
    """Return the class IDs visible to the authenticated user."""
    role = payload.get("role")

    if role == "super_admin":
        return db.query(SchoolClass.id)

    if role == "admin":
        return db.query(SchoolClass.id).filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    if role == "teacher":
        teacher = get_current_teacher(payload, db)

        return (
            db.query(Schedule.class_id)
            .join(SchoolClass, Schedule.class_id == SchoolClass.id)
            .filter(
                Schedule.teacher_id == teacher.id,
                SchoolClass.establishment_id == teacher.establishment_id
            )
            .distinct()
        )

    if role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            return db.query(SchoolClass.id).filter(False)

        return db.query(SchoolClass.id).filter(
            SchoolClass.id == student.class_id,
            SchoolClass.establishment_id == student.establishment_id
        )

    if role == "parent":
        parent = get_current_parent(payload, db)

        return (
            db.query(Student.class_id)
            .join(ParentStudent, ParentStudent.student_id == Student.id)
            .join(SchoolClass, SchoolClass.id == Student.class_id)
            .filter(
                ParentStudent.parent_id == parent.parent_id,
                Student.establishment_id == parent.establishment_id,
                SchoolClass.establishment_id == parent.establishment_id,
                Student.class_id.isnot(None)
            )
            .distinct()
        )

    raise HTTPException(status_code=403, detail="Access denied.")


def _teacher_has_class_subject(
    db: Session,
    teacher: Teacher,
    class_id: int,
    subject_id: int
) -> bool:
    return (
        db.query(Schedule)
        .join(SchoolClass, Schedule.class_id == SchoolClass.id)
        .join(Subject, Schedule.subject_id == Subject.id)
        .filter(
            Schedule.teacher_id == teacher.id,
            Schedule.class_id == class_id,
            Schedule.subject_id == subject_id,
            SchoolClass.establishment_id == teacher.establishment_id,
            Subject.establishment_id == teacher.establishment_id
        )
        .first()
        is not None
    )


def _homework_teacher_query(query, teacher: Teacher):
    """Restrict a teacher to classes and subjects assigned to them."""
    return (
        query
        .join(
            Schedule,
            (Schedule.class_id == Homework.class_id)
            & (Schedule.subject_id == Homework.subject_id)
        )
        .join(SchoolClass, SchoolClass.id == Homework.class_id)
        .join(Subject, Subject.id == Homework.subject_id)
        .filter(
            Schedule.teacher_id == teacher.id,
            Homework.establishment_id == teacher.establishment_id,
            SchoolClass.establishment_id == teacher.establishment_id,
            Subject.establishment_id == teacher.establishment_id
        )
        .distinct()
    )


@app.post("/homeworks", response_model=HomeworkResponse, status_code=201)
def create_homework(
    homework_data: HomeworkCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    school_class = db.query(SchoolClass).filter(
        SchoolClass.id == homework_data.class_id
    ).first()

    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found.")

    if (
        role == "admin"
        and school_class.establishment_id != payload.get("establishment_id")
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot publish homework for another establishment."
        )

    subject = db.query(Subject).filter(
        Subject.id == homework_data.subject_id,
        Subject.establishment_id == school_class.establishment_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    teacher_id = None

    if role == "teacher":
        teacher = get_current_teacher(payload, db)

        if (
            teacher.establishment_id != school_class.establishment_id
            or not _teacher_has_class_subject(
                db, teacher, school_class.id, subject.id
            )
        ):
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this class and subject."
            )

        teacher_id = teacher.id

    new_homework = Homework(
        establishment_id=school_class.establishment_id,
        class_id=school_class.id,
        subject_id=subject.id,
        teacher_id=teacher_id,
        title=homework_data.title,
        instructions=homework_data.instructions,
        deadline=homework_data.deadline
    )

    db.add(new_homework)

    try:
        db.commit()
        db.refresh(new_homework)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not create homework."
        )

    return new_homework


@app.get("/homeworks", response_model=list[HomeworkResponse])
def get_homeworks(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in [
        "admin", "super_admin", "teacher", "student", "parent"
    ]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Homework)

    if role == "admin":
        query = query.filter(
            Homework.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = _homework_teacher_query(query, teacher)

    elif role in ["student", "parent"]:
        visible_classes = _homework_class_query(payload, db)

        if role == "student":
            student = get_current_student(payload, db)
            establishment_id = student.establishment_id
        else:
            parent = get_current_parent(payload, db)
            establishment_id = parent.establishment_id

        query = query.filter(
            Homework.class_id.in_(visible_classes),
            Homework.establishment_id == establishment_id
        )

    return query.order_by(Homework.deadline.asc()).all()


@app.get("/homeworks/{homework_id}", response_model=HomeworkResponse)
def get_homework(
    homework_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in [
        "admin", "super_admin", "teacher", "student", "parent"
    ]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Homework).filter(
        Homework.id == homework_id
    )

    if role == "admin":
        query = query.filter(
            Homework.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = _homework_teacher_query(query, teacher)

    elif role in ["student", "parent"]:
        visible_classes = _homework_class_query(payload, db)

        if role == "student":
            student = get_current_student(payload, db)
            establishment_id = student.establishment_id
        else:
            parent = get_current_parent(payload, db)
            establishment_id = parent.establishment_id

        query = query.filter(
            Homework.class_id.in_(visible_classes),
            Homework.establishment_id == establishment_id
        )

    homework = query.first()

    if homework is None:
        raise HTTPException(
            status_code=404,
            detail="Homework not found."
        )

    return homework


@app.put("/homeworks/{homework_id}", response_model=HomeworkResponse)
def update_homework(
    homework_id: int,
    homework_data: HomeworkCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    query = db.query(Homework).filter(
        Homework.id == homework_id
    )

    if role == "admin":
        query = query.filter(
            Homework.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        query = _homework_teacher_query(query, teacher)

    homework = query.first()

    if homework is None:
        raise HTTPException(
            status_code=404,
            detail="Homework not found."
        )

    school_class = db.query(SchoolClass).filter(
        SchoolClass.id == homework_data.class_id,
        SchoolClass.establishment_id == homework.establishment_id
    ).first()

    subject = db.query(Subject).filter(
        Subject.id == homework_data.subject_id,
        Subject.establishment_id == homework.establishment_id
    ).first()

    if school_class is None or subject is None:
        raise HTTPException(
            status_code=404,
            detail="Class or subject not found in this establishment."
        )

    if role == "teacher" and not _teacher_has_class_subject(
        db, teacher, school_class.id, subject.id
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this class and subject."
        )

    homework.class_id = school_class.id
    homework.subject_id = subject.id
    homework.title = homework_data.title
    homework.instructions = homework_data.instructions
    homework.deadline = homework_data.deadline

    if role == "teacher":
        homework.teacher_id = teacher.id

    try:
        db.commit()
        db.refresh(homework)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not update homework."
        )

    return homework


@app.delete("/homeworks/{homework_id}")
def delete_homework(
    homework_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Homework).filter(
        Homework.id == homework_id
    )

    if role == "admin":
        query = query.filter(
            Homework.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = _homework_teacher_query(query, teacher)

    homework = query.first()

    if homework is None:
        raise HTTPException(
            status_code=404,
            detail="Homework not found."
        )

    db.delete(homework)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not delete homework."
        )

    return {"message": "Homework deleted successfully."}


# =========================
# ASSESSMENTS HELPERS
# =========================

def _assessment_teacher_query(query, teacher: Teacher):
    """Restrict a teacher to their assigned class/subject assessments."""
    return (
        query
        .join(
            Schedule,
            (Schedule.class_id == Assessment.class_id)
            & (Schedule.subject_id == Assessment.subject_id)
        )
        .join(SchoolClass, SchoolClass.id == Assessment.class_id)
        .join(Subject, Subject.id == Assessment.subject_id)
        .filter(
            Schedule.teacher_id == teacher.id,
            Assessment.establishment_id == teacher.establishment_id,
            SchoolClass.establishment_id == teacher.establishment_id,
            Subject.establishment_id == teacher.establishment_id
        )
        .distinct()
    )


@app.post("/assessments", response_model=AssessmentResponse, status_code=201)
def create_assessment(
    assessment_data: AssessmentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    assessment_type = (
        assessment_data.assessment_type.strip().lower()
        if assessment_data.assessment_type
        else ""
    )

    if assessment_type not in ["control", "exam", "oral"]:
        raise HTTPException(
            status_code=400,
            detail="assessment_type must be control, exam or oral."
        )

    school_class = db.query(SchoolClass).filter(
        SchoolClass.id == assessment_data.class_id
    ).first()

    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found.")

    if (
        role == "admin"
        and school_class.establishment_id != payload.get("establishment_id")
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot schedule an assessment for another establishment."
        )

    subject = db.query(Subject).filter(
        Subject.id == assessment_data.subject_id,
        Subject.establishment_id == school_class.establishment_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    teacher_id = None

    if role == "teacher":
        teacher = get_current_teacher(payload, db)

        if (
            teacher.establishment_id != school_class.establishment_id
            or not _teacher_has_class_subject(
                db, teacher, school_class.id, subject.id
            )
        ):
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this class and subject."
            )

        teacher_id = teacher.id

    new_assessment = Assessment(
        establishment_id=school_class.establishment_id,
        class_id=school_class.id,
        subject_id=subject.id,
        teacher_id=teacher_id,
        title=assessment_data.title,
        assessment_type=assessment_type,
        scheduled_at=assessment_data.scheduled_at,
        duration_minutes=assessment_data.duration_minutes,
        description=assessment_data.description
    )

    db.add(new_assessment)

    try:
        db.commit()
        db.refresh(new_assessment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not create assessment."
        )

    return new_assessment


@app.get("/assessments", response_model=list[AssessmentResponse])
def get_assessments(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in [
        "admin", "super_admin", "teacher", "student", "parent"
    ]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Assessment)

    if role == "admin":
        query = query.filter(
            Assessment.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = _assessment_teacher_query(query, teacher)

    elif role in ["student", "parent"]:
        visible_classes = _homework_class_query(payload, db)

        if role == "student":
            student = get_current_student(payload, db)
            establishment_id = student.establishment_id
        else:
            parent = get_current_parent(payload, db)
            establishment_id = parent.establishment_id

        query = query.filter(
            Assessment.class_id.in_(visible_classes),
            Assessment.establishment_id == establishment_id
        )

    return query.order_by(Assessment.scheduled_at.asc()).all()


@app.get("/assessments/{assessment_id}", response_model=AssessmentResponse)
def get_assessment(
    assessment_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in [
        "admin", "super_admin", "teacher", "student", "parent"
    ]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Assessment).filter(
        Assessment.id == assessment_id
    )

    if role == "admin":
        query = query.filter(
            Assessment.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = _assessment_teacher_query(query, teacher)

    elif role in ["student", "parent"]:
        visible_classes = _homework_class_query(payload, db)

        if role == "student":
            student = get_current_student(payload, db)
            establishment_id = student.establishment_id
        else:
            parent = get_current_parent(payload, db)
            establishment_id = parent.establishment_id

        query = query.filter(
            Assessment.class_id.in_(visible_classes),
            Assessment.establishment_id == establishment_id
        )

    assessment = query.first()

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not found."
        )

    return assessment


@app.put("/assessments/{assessment_id}", response_model=AssessmentResponse)
def update_assessment(
    assessment_id: int,
    assessment_data: AssessmentCreate,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    assessment_type = (
        assessment_data.assessment_type.strip().lower()
        if assessment_data.assessment_type
        else ""
    )

    if assessment_type not in ["control", "exam", "oral"]:
        raise HTTPException(
            status_code=400,
            detail="assessment_type must be control, exam or oral."
        )

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    query = db.query(Assessment).filter(
        Assessment.id == assessment_id
    )

    if role == "admin":
        query = query.filter(
            Assessment.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        query = _assessment_teacher_query(query, teacher)

    assessment = query.first()

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not found."
        )

    school_class = db.query(SchoolClass).filter(
        SchoolClass.id == assessment_data.class_id,
        SchoolClass.establishment_id == assessment.establishment_id
    ).first()

    subject = db.query(Subject).filter(
        Subject.id == assessment_data.subject_id,
        Subject.establishment_id == assessment.establishment_id
    ).first()

    if school_class is None or subject is None:
        raise HTTPException(
            status_code=404,
            detail="Class or subject not found in this establishment."
        )

    if role == "teacher" and not _teacher_has_class_subject(
        db, teacher, school_class.id, subject.id
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this class and subject."
        )

    assessment.class_id = school_class.id
    assessment.subject_id = subject.id
    assessment.title = assessment_data.title
    assessment.assessment_type = assessment_type
    assessment.scheduled_at = assessment_data.scheduled_at
    assessment.duration_minutes = assessment_data.duration_minutes
    assessment.description = assessment_data.description

    if role == "teacher":
        assessment.teacher_id = teacher.id

    try:
        db.commit()
        db.refresh(assessment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not update assessment."
        )

    return assessment


@app.delete("/assessments/{assessment_id}")
def delete_assessment(
    assessment_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Assessment).filter(
        Assessment.id == assessment_id
    )

    if role == "admin":
        query = query.filter(
            Assessment.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = _assessment_teacher_query(query, teacher)

    assessment = query.first()

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment not found."
        )

    db.delete(assessment)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not delete assessment."
        )

    return {"message": "Assessment deleted successfully."}


# =========================
# CALENDAR
# =========================

@app.get("/calendar")
def get_calendar_events(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Return calendar events visible to the authenticated user:
    weekly schedules, homework deadlines and assessments.
    """
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    allowed_roles = [
        "admin", "super_admin", "teacher", "student", "parent"
    ]

    if role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Access denied.")

    visible_class_ids = None
    current_teacher = None
    establishment_id = payload.get("establishment_id")

    if role == "teacher":
        current_teacher = get_current_teacher(payload, db)
        establishment_id = current_teacher.establishment_id

    elif role == "student":
        student = get_current_student(payload, db)
        establishment_id = student.establishment_id
        visible_class_ids = _homework_class_query(payload, db)

    elif role == "parent":
        parent = get_current_parent(payload, db)
        establishment_id = parent.establishment_id
        visible_class_ids = _homework_class_query(payload, db)

    events = []

    schedule_query = (
        db.query(Schedule, SchoolClass, Subject, Teacher)
        .join(SchoolClass, Schedule.class_id == SchoolClass.id)
        .join(Subject, Schedule.subject_id == Subject.id)
        .outerjoin(
            Teacher,
            (Schedule.teacher_id == Teacher.id)
            & (Teacher.establishment_id == SchoolClass.establishment_id)
        )
        .filter(
            SchoolClass.establishment_id == Subject.establishment_id
        )
    )

    if role == "admin":
        schedule_query = schedule_query.filter(
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    elif role == "teacher":
        schedule_query = schedule_query.filter(
            Schedule.teacher_id == current_teacher.id,
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    elif role in ["student", "parent"]:
        schedule_query = schedule_query.filter(
            Schedule.class_id.in_(visible_class_ids),
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    for schedule, school_class, subject, teacher in schedule_query.all():
        events.append({
            "event_id": f"schedule-{schedule.id}",
            "event_type": "schedule",
            "title": f"Class - {subject.name}",
            "event_date": None,
            "day_of_week": schedule.day_of_week,
            "start_time": schedule.start_time,
            "end_time": schedule.end_time,
            "class_id": school_class.id,
            "class_name": school_class.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
            "teacher_id": teacher.id if teacher else None,
            "teacher_name": (
                f"{teacher.first_name} {teacher.last_name}"
                if teacher else None
            )
        })

    homework_query = (
        db.query(Homework, SchoolClass, Subject, Teacher)
        .join(SchoolClass, Homework.class_id == SchoolClass.id)
        .join(Subject, Homework.subject_id == Subject.id)
        .outerjoin(
            Teacher,
            (Homework.teacher_id == Teacher.id)
            & (Teacher.establishment_id == SchoolClass.establishment_id)
        )
        .filter(
            Homework.establishment_id == SchoolClass.establishment_id,
            Homework.establishment_id == Subject.establishment_id
        )
    )

    if role == "admin":
        homework_query = homework_query.filter(
            Homework.establishment_id == establishment_id,
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    elif role == "teacher":
        homework_query = (
            homework_query
            .join(
                Schedule,
                (Schedule.class_id == Homework.class_id)
                & (Schedule.subject_id == Homework.subject_id)
            )
            .filter(
                Schedule.teacher_id == current_teacher.id,
                Homework.establishment_id == establishment_id,
                SchoolClass.establishment_id == establishment_id,
                Subject.establishment_id == establishment_id
            )
            .distinct()
        )

    elif role in ["student", "parent"]:
        homework_query = homework_query.filter(
            Homework.class_id.in_(visible_class_ids),
            Homework.establishment_id == establishment_id,
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    for homework, school_class, subject, teacher in homework_query.all():
        events.append({
            "event_id": f"homework-{homework.id}",
            "event_type": "homework",
            "title": homework.title,
            "event_date": (
                homework.deadline.isoformat()
                if homework.deadline else None
            ),
            "deadline": (
                homework.deadline.isoformat()
                if homework.deadline else None
            ),
            "instructions": homework.instructions,
            "assigned_at": (
                homework.assigned_at.isoformat()
                if getattr(homework, "assigned_at", None) else None
            ),
            "class_id": school_class.id,
            "class_name": school_class.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
            "teacher_id": teacher.id if teacher else None,
            "teacher_name": (
                f"{teacher.first_name} {teacher.last_name}"
                if teacher else None
            )
        })

    assessment_query = (
        db.query(Assessment, SchoolClass, Subject, Teacher)
        .join(SchoolClass, Assessment.class_id == SchoolClass.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .outerjoin(
            Teacher,
            (Assessment.teacher_id == Teacher.id)
            & (Teacher.establishment_id == SchoolClass.establishment_id)
        )
        .filter(
            Assessment.establishment_id == SchoolClass.establishment_id,
            Assessment.establishment_id == Subject.establishment_id
        )
    )

    if role == "admin":
        assessment_query = assessment_query.filter(
            Assessment.establishment_id == establishment_id,
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    elif role == "teacher":
        assessment_query = (
            assessment_query
            .join(
                Schedule,
                (Schedule.class_id == Assessment.class_id)
                & (Schedule.subject_id == Assessment.subject_id)
            )
            .filter(
                Schedule.teacher_id == current_teacher.id,
                Assessment.establishment_id == establishment_id,
                SchoolClass.establishment_id == establishment_id,
                Subject.establishment_id == establishment_id
            )
            .distinct()
        )

    elif role in ["student", "parent"]:
        assessment_query = assessment_query.filter(
            Assessment.class_id.in_(visible_class_ids),
            Assessment.establishment_id == establishment_id,
            SchoolClass.establishment_id == establishment_id,
            Subject.establishment_id == establishment_id
        )

    for assessment, school_class, subject, teacher in assessment_query.all():
        events.append({
            "event_id": f"assessment-{assessment.id}",
            "event_type": "assessment",
            "title": assessment.title,
            "assessment_type": assessment.assessment_type,
            "event_date": (
                assessment.scheduled_at.isoformat()
                if assessment.scheduled_at else None
            ),
            "scheduled_at": (
                assessment.scheduled_at.isoformat()
                if assessment.scheduled_at else None
            ),
            "duration_minutes": assessment.duration_minutes,
            "description": assessment.description,
            "class_id": school_class.id,
            "class_name": school_class.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
            "teacher_id": teacher.id if teacher else None,
            "teacher_name": (
                f"{teacher.first_name} {teacher.last_name}"
                if teacher else None
            )
        })

    events.sort(key=lambda event: event["event_date"] or "")

    return {"events": events}


# ============================================================
# SCHOOL REGISTRATION
# ============================================================

@app.post("/register-school")
def register_school(
    data: RegistrationRequestCreate,
    db: Session = Depends(get_db)
):
    email = str(data.email).strip().lower()
    school_name = data.establishment_name.strip()
    full_name = data.responsible_full_name.strip()
    phone = data.phone.strip()

    if not school_name or not full_name or not phone:
        raise HTTPException(
            status_code=400,
            detail="Please complete all required fields."
        )

    existing_user = db.query(User).filter(
        User.email.ilike(email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="This email is already registered."
        )

    existing_establishment_email = db.query(Establishment).filter(
        Establishment.email.ilike(email)
    ).first()

    if existing_establishment_email:
        raise HTTPException(
            status_code=409,
            detail="This email is already used by an establishment."
        )

    existing_school = db.query(Establishment).filter(
        Establishment.name.ilike(school_name)
    ).first()

    if existing_school:
        raise HTTPException(
            status_code=409,
            detail="This school is already registered."
        )

    existing_request = db.query(RegistrationRequest).filter(
        RegistrationRequest.email.ilike(email),
        RegistrationRequest.status == "pending"
    ).first()

    if existing_request:
        raise HTTPException(
            status_code=409,
            detail="A registration request with this email is already pending."
        )

    new_request = RegistrationRequest(
        establishment_name=school_name,
        responsible_full_name=full_name,
        email=email,
        phone=phone,
        address=data.address.strip() if data.address else None,
        notes=data.notes.strip() if data.notes else None,
        status="pending"
    )

    db.add(new_request)

    try:
        db.commit()
        db.refresh(new_request)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not submit this registration request."
        )

    notification_sent = False
    admin_email = os.getenv("SUPER_ADMIN_EMAIL")

    if admin_email:
        safe_school = html.escape(school_name)
        safe_name = html.escape(full_name)
        safe_email = html.escape(email)
        safe_phone = html.escape(phone)
        safe_address = html.escape(data.address or "Non renseignée")
        safe_notes = html.escape(data.notes or "Aucune")

        frontend_base = (os.getenv("FRONTEND_URL") or "").strip().rstrip("/")
        created_at = new_request.created_at
        safe_date = html.escape(
            created_at.strftime("%d/%m/%Y à %H:%M") if created_at else ""
        )

        def _row(label, value):
            return (
                '<tr><td style="padding:6px 12px 6px 0;color:#888888;'
                f'vertical-align:top;width:120px;">{label}</td>'
                f'<td style="padding:6px 0;">{value}</td></tr>'
            )

        notif_body = (
            "<p>Une nouvelle école souhaite rejoindre NEXORA.</p>"
            '<table role="presentation" cellpadding="0" cellspacing="0" '
            'style="width:100%;font-size:14px;">'
            + _row("École", f"<strong>{safe_school}</strong>")
            + _row("Responsable", safe_name)
            + _row("Email", safe_email)
            + _row("Téléphone", safe_phone)
            + _row("Adresse", safe_address)
            + _row("Notes", safe_notes)
            + _row("Date", safe_date)
            + "</table>"
        )

        if frontend_base:
            notif_body += email_button(
                frontend_base,
                "Voir les demandes d'inscription"
            )
        else:
            notif_body += (
                "<p>Connectez-vous à votre espace Super Admin "
                "pour examiner cette demande.</p>"
            )

        email_content = email_layout(
            "Nouvelle demande d'inscription",
            notif_body
        )

        try:
            send_email(
                to=admin_email,
                subject="Nouvelle demande d'inscription - NEXORA",
                html_content=email_content
            )
            notification_sent = True
        except Exception as e:
            print("EMAIL ERROR (new request notification):", repr(e))
            notification_sent = False

    return {
        "message": "Registration request submitted successfully.",
        "request_id": new_request.id,
        "status": new_request.status,
        "notification_sent": notification_sent
    }


# ============================================================
# SUPER ADMIN - LIST REGISTRATION REQUESTS
# ============================================================

@app.get(
    "/super-admin/registration-requests",
    response_model=list[RegistrationRequestResponse]
)
def get_registration_requests(
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can view registration requests."
        )

    return (
        db.query(RegistrationRequest)
        .order_by(RegistrationRequest.created_at.desc())
        .all()
    )


def email_layout(title: str, body_html: str) -> str:
    """Responsive NEXORA email wrapper (table layout, 600px max width)."""
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
</head>
<body style="margin:0;padding:0;background:#f6f1ec;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="background:#f6f1ec;padding:24px 12px;">
  <tr>
    <td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
             style="max-width:600px;background:#ffffff;border-radius:12px;
             overflow:hidden;font-family:Arial,Helvetica,sans-serif;color:#292929;">
        <tr>
          <td style="background:#e98236;padding:20px 28px;color:#ffffff;
              font-size:22px;font-weight:bold;letter-spacing:1px;">
            NEXORA
          </td>
        </tr>
        <tr>
          <td style="padding:28px;font-size:15px;line-height:1.6;">
            <h2 style="margin:0 0 16px;color:#e98236;font-size:20px;">
              {html.escape(title)}
            </h2>
            {body_html}
          </td>
        </tr>
        <tr>
          <td style="padding:16px 28px;background:#faf7f4;color:#888888;
              font-size:12px;">
            Cet email a été envoyé automatiquement par NEXORA.
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
</body>
</html>"""


def email_button(url: str, label: str) -> str:
    return (
        '<p style="margin:24px 0;">'
        f'<a href="{html.escape(url, quote=True)}" '
        'style="display:inline-block;background:#e98236;color:#ffffff;'
        'padding:12px 22px;text-decoration:none;border-radius:6px;'
        f'font-weight:bold;">{html.escape(label)}</a></p>'
    )


def build_activation_email(
    full_name: str,
    setup_url: str,
    school_name: str = ""
) -> str:
    safe_name = html.escape(full_name)
    safe_school = html.escape(school_name)
    school_html = (
        f" pour l'établissement <strong>{safe_school}</strong>"
        if school_name else ""
    )

    body = f"""
            <p>Bonjour {safe_name},</p>
            <p><strong>Félicitations !</strong> Votre demande d'inscription{school_html}
            a été acceptée.</p>
            <p>Votre compte administrateur a été créé. Pour l'activer,
            définissez votre mot de passe avec le bouton ci-dessous.</p>
            {email_button(setup_url, "Définir mon mot de passe")}
            <p style="font-size:13px;color:#666666;">
              Ce lien expire dans 30 minutes et ne peut être utilisé qu'une fois.
            </p>
            <p style="font-size:12px;color:#888888;">
              Si le bouton ne fonctionne pas, copiez ce lien dans votre
              navigateur :<br>
              <span style="word-break:break-all;">{html.escape(setup_url)}</span>
            </p>"""

    return email_layout("Votre inscription est acceptée", body)


# ============================================================
# SUPER ADMIN - ACCEPT REGISTRATION REQUEST
# ============================================================

@app.post("/super-admin/registration-requests/{request_id}/accept")
def accept_registration_request(
    request_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can accept registration requests."
        )

    try:
        registration = (
            db.query(RegistrationRequest)
            .filter(RegistrationRequest.id == request_id)
            .with_for_update()
            .first()
        )

        if registration is None:
            raise HTTPException(
                status_code=404,
                detail="Registration request not found."
            )

        if registration.status != "pending":
            raise HTTPException(
                status_code=409,
                detail="This request has already been reviewed."
            )

        email = registration.email.strip().lower()
        school_name = registration.establishment_name.strip()

        if db.query(User).filter(User.email.ilike(email)).first():
            raise HTTPException(
                status_code=409,
                detail="This email is already used by another account."
            )

        if db.query(Establishment).filter(
            Establishment.email.ilike(email)
        ).first():
            raise HTTPException(
                status_code=409,
                detail="This email is already used by another establishment."
            )

        if db.query(Establishment).filter(
            Establishment.name.ilike(school_name)
        ).first():
            raise HTTPException(
                status_code=409,
                detail="This school name is already registered."
            )

        establishment = Establishment(
            name=school_name,
            address=registration.address,
            email=email,
            phone=registration.phone
        )

        db.add(establishment)
        db.flush()

        temporary_password = secrets.token_urlsafe(32)

        admin_user = User(
            establishment_id=establishment.id,
            full_name=registration.responsible_full_name,
            email=email,
            password_hash=hash_password(temporary_password),
            role="admin",
            is_active=False
        )

        db.add(admin_user)
        db.flush()

        raw_token, token_hash = generate_password_setup_token()

        setup_token = PasswordSetupToken(
            user_id=admin_user.id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30)
        )

        db.add(setup_token)

        registration.status = "accepted"
        registration.reviewed_at = datetime.now(timezone.utc)
        registration.reviewed_by_user_id = int(payload["sub"])
        registration.establishment_id = establishment.id

        db.commit()
        db.refresh(establishment)
        db.refresh(admin_user)

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account or establishment with this email or name already exists."
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not accept this registration request."
        )

    frontend_url = os.getenv("FRONTEND_URL")

    if not frontend_url:
        return {
            "message": "Request accepted, but FRONTEND_URL is not configured.",
            "establishment_id": establishment.id,
            "admin_user_id": admin_user.id,
            "email_sent": False
        }

    setup_url = (
        f"{frontend_url.rstrip('/')}/set-new-password"
        f"?token={raw_token}"
    )

    email_content = build_activation_email(
        admin_user.full_name,
        setup_url,
        establishment.name
    )

    try:
        send_email(
            to=email,
            subject="Votre inscription à NEXORA a été acceptée !",
            html_content=email_content
        )
        email_sent = True
    except Exception as e:
        print("EMAIL ERROR:", repr(e))
        email_sent = False

    return {
        "message": "Registration request accepted.",
        "establishment_id": establishment.id,
        "admin_user_id": admin_user.id,
        "email_sent": email_sent
    }


# ============================================================
# SUPER ADMIN - REJECT REGISTRATION REQUEST
# ============================================================

@app.post("/super-admin/registration-requests/{request_id}/reject")
def reject_registration_request(
    request_id: int,
    data: RegistrationReject,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can reject registration requests."
        )

    try:
        registration = (
            db.query(RegistrationRequest)
            .filter(RegistrationRequest.id == request_id)
            .with_for_update()
            .first()
        )

        if registration is None:
            raise HTTPException(
                status_code=404,
                detail="Registration request not found."
            )

        if registration.status != "pending":
            raise HTTPException(
                status_code=409,
                detail="This request has already been reviewed."
            )

        registration.status = "rejected"
        registration.reviewed_at = datetime.now(timezone.utc)
        registration.reviewed_by_user_id = int(payload["sub"])
        registration.rejection_reason = (
            data.reason.strip() if data.reason else None
        )

        db.commit()
        db.refresh(registration)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not reject this registration request."
        )

    email_sent = False
    safe_name = html.escape(registration.responsible_full_name)

    reason_html = ""

    if registration.rejection_reason:
        reason_html = (
            "<p><strong>Motif :</strong> "
            + html.escape(registration.rejection_reason)
            + "</p>"
        )

    email_content = email_layout(
        "Votre demande d'inscription",
        f"""
            <p>Bonjour {safe_name},</p>
            <p>Après examen, votre demande d'inscription
            n'a malheureusement pas été acceptée.</p>
            {reason_html}
            <p>Merci pour votre intérêt envers NEXORA.</p>"""
    )

    try:
        send_email(
            to=registration.email,
            subject="Mise à jour de votre demande NEXORA",
            html_content=email_content
        )
        email_sent = True
    except Exception as e:
        print("EMAIL ERROR (reject):", repr(e))
        email_sent = False

    return {
        "message": "Registration request rejected.",
        "status": registration.status,
        "email_sent": email_sent
    }


# ============================================================
# SUPER ADMIN - RESEND ACTIVATION EMAIL
# ============================================================

@app.post("/super-admin/registration-requests/{request_id}/resend-activation")
def resend_activation_email(
    request_id: int,
    token: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can resend activation emails."
        )

    frontend_url = os.getenv("FRONTEND_URL")

    if not frontend_url:
        raise HTTPException(
            status_code=500,
            detail="FRONTEND_URL is not configured on the server."
        )

    try:
        registration = (
            db.query(RegistrationRequest)
            .filter(RegistrationRequest.id == request_id)
            .with_for_update()
            .first()
        )

        if registration is None:
            raise HTTPException(
                status_code=404,
                detail="Registration request not found."
            )

        if registration.status != "accepted":
            raise HTTPException(
                status_code=409,
                detail="Only accepted requests can receive an activation email."
            )

        admin_user = (
            db.query(User)
            .filter(
                User.establishment_id == registration.establishment_id,
                User.role == "admin",
                User.email.ilike(registration.email.strip())
            )
            .first()
        )

        if admin_user is None:
            raise HTTPException(
                status_code=404,
                detail="Administrator account not found for this request."
            )

        if admin_user.is_active:
            raise HTTPException(
                status_code=409,
                detail="This account is already activated."
            )

        now = datetime.now(timezone.utc)

        # Only the newest link should work
        (
            db.query(PasswordSetupToken)
            .filter(
                PasswordSetupToken.user_id == admin_user.id,
                PasswordSetupToken.used_at.is_(None)
            )
            .update({"used_at": now}, synchronize_session=False)
        )

        raw_token, token_hash = generate_password_setup_token()

        db.add(
            PasswordSetupToken(
                user_id=admin_user.id,
                token_hash=token_hash,
                expires_at=now + timedelta(minutes=30)
            )
        )

        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create a new activation link."
        )

    setup_url = (
        f"{frontend_url.rstrip('/')}/set-new-password"
        f"?token={raw_token}"
    )

    try:
        send_email(
            to=admin_user.email,
            subject="Votre lien d'activation NEXORA",
            html_content=build_activation_email(
                admin_user.full_name,
                setup_url,
                registration.establishment_name
            )
        )
        email_sent = True
    except Exception as e:
        print("EMAIL ERROR (resend activation):", repr(e))
        email_sent = False

    return {
        "message": "A new activation link was created.",
        "email_sent": email_sent
    }


# ============================================================
# SET NEW PASSWORD - ACTIVATE ADMIN ACCOUNT
# ============================================================

@app.post("/set-new-password")
def set_new_password(
    data: PasswordSetupRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_password_setup_token(data.token)

    try:
        setup_token = (
            db.query(PasswordSetupToken)
            .filter(PasswordSetupToken.token_hash == token_hash)
            .with_for_update()
            .first()
        )

        if setup_token is None:
            raise HTTPException(
                status_code=400,
                detail="Invalid password setup link."
            )

        now = datetime.now(timezone.utc)

        if setup_token.used_at is not None:
            raise HTTPException(
                status_code=400,
                detail="This password setup link has already been used."
            )

        expires_at = setup_token.expires_at

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= now:
            raise HTTPException(
                status_code=400,
                detail="This password setup link has expired."
            )

        user = db.query(User).filter(
            User.id == setup_token.user_id
        ).with_for_update().first()

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="Account not found."
            )

        if user.is_active:
            raise HTTPException(
                status_code=409,
                detail="This account is already activated."
            )

        if len(data.new_password.encode("utf-8")) > 72:
            raise HTTPException(
                status_code=400,
                detail="Password must not exceed 72 UTF-8 bytes."
            )

        user.password_hash = hash_password(data.new_password)
        user.is_active = True
        setup_token.used_at = now

        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not activate the account."
        )

    return {
        "message": "Password created successfully. Your account is now active."
    }