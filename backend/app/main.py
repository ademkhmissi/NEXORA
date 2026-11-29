
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import engine, Base, get_db
from app import models  # Import tous les modèles pour enregistrer les tables
from app.schemas import (
    EstablishmentCreate, EstablishmentResponse, EstablishmentUpdate,
    UserCreate, UserResponse, UserUpdate,
    StudentCreate, StudentResponse,
    TeacherCreate, TeacherResponse,
    SchoolClassCreate, SchoolClassResponse,
    SubjectCreate, SubjectResponse,
    ParentCreate, ParentResponse,GradeCreate,
GradeResponse,AttendanceCreate,
AttendanceResponse,ScheduleCreate,
ScheduleResponse,FeeCreate,
FeeResponse,PaymentCreate,
PaymentResponse,LoginRequest,TokenResponse,ParentStudentCreate,
ParentStudentResponse,
    HomeworkCreate, HomeworkResponse,
    AssessmentCreate, AssessmentResponse,
)
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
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
    Grade,Attendance,Schedule,Fee,Payment,
    Homework, Assessment,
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

    query = db.query(Schedule).filter(
        Schedule.day_of_week == day_of_week,
        Schedule.class_id == class_id
    )

    if exclude_schedule_id is not None:
        query = query.filter(Schedule.id != exclude_schedule_id)

    existing_schedules = query.all()

    for existing in existing_schedules:
        if not existing.start_time or not existing.end_time:
            continue

        existing_start = datetime.strptime(
            existing.start_time, "%H:%M"
        )
        existing_end = datetime.strptime(
            existing.end_time, "%H:%M"
        )

        existing_start_minutes = (
            existing_start.hour * 60 + existing_start.minute
        )
        existing_end_minutes = (
            existing_end.hour * 60 + existing_end.minute
        )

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
        teacher_query = db.query(Schedule).filter(
            Schedule.day_of_week == day_of_week,
            Schedule.teacher_id == teacher_id
        )

        if exclude_schedule_id is not None:
            teacher_query = teacher_query.filter(
                Schedule.id != exclude_schedule_id
            )

        for existing in teacher_query.all():
            if not existing.start_time or not existing.end_time:
                continue

            existing_start = datetime.strptime(
                existing.start_time, "%H:%M"
            )
            existing_end = datetime.strptime(
                existing.end_time, "%H:%M"
            )

            existing_start_minutes = (
                existing_start.hour * 60 + existing_start.minute
            )
            existing_end_minutes = (
                existing_end.hour * 60 + existing_end.minute
            )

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


def get_authenticated_payload(token, db: Session) -> dict:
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "https://nexora-khaki-eight.vercel.app",
    ],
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
# GET ALL ESTABLISHMENTS
# =========================

# =========================
# GET - ALL ESTABLISHMENTS
# =========================


# =========================
# GET - ALL ESTABLISHMENTS
# =========================

@app.get("/establishments", response_model=list[EstablishmentResponse])
def get_establishments(
    token: str = Depends(security),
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
    token: str = Depends(security),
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
    token: str = Depends(security),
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
    token: str = Depends(security),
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
    token: str = Depends(security),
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
# GET - CURRENT USER PROFILE
# =========================

@app.get("/me", response_model=UserResponse)
def get_current_user(
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    user_id = payload.get("sub")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token."
        )

    user = db.query(User).filter(
        User.id == int(user_id)
    ).first()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User not found or inactive."
        )

    return user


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
    token: str = Depends(security),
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
    token: str = Depends(security),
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

# =========================
# GET - USER BY ID
# =========================

@app.get("/users/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    token: str = Depends(security),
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


# =========================
# PUT - UPDATE USER
# =========================


@app.put("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user: UserUpdate,
    token: str = Depends(security),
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
    token: str = Depends(security),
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

    db.delete(user)

    try:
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
    token: str = Depends(security),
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

# =========================
# GET - ALL STUDENTS
# =========================

@app.get("/students", response_model=list[StudentResponse])
def get_students(
    token: str = Depends(security),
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
    token: str = Depends(security),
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
    token: str = Depends(security),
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
    token: str = Depends(security),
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

    db.delete(student)

    try:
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


# =========================
# POST - CREATE TEACHER
# =========================


# =========================
# POST - CREATE TEACHER
# =========================

@app.post("/teachers", response_model=TeacherResponse, status_code=201)
def create_teacher(
    teacher: TeacherCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to create teachers."
        )

    if current_role == "admin":
        if teacher.establishment_id != current_establishment_id:
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    establishment = db.query(Establishment).filter(
        Establishment.id == teacher.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Establishment not found."
        )

    new_teacher = Teacher(
        establishment_id=teacher.establishment_id,
        first_name=teacher.first_name,
        last_name=teacher.last_name,
        email=teacher.email
    )

    db.add(new_teacher)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create teacher. Check for duplicate data."
        )

    db.refresh(new_teacher)

    return new_teacher


# =========================
# GET - ALL TEACHERS
# =========================

@app.get("/teachers", response_model=list[TeacherResponse])
def get_teachers(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Teacher)

    if role == "admin":
        query = query.filter(Teacher.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        current_teacher = get_current_teacher(payload, db)
        query = query.filter(Teacher.id == current_teacher.id)
    elif role == "parent":
        parent_user = get_current_parent(payload, db)
        query = query.join(
            Schedule, Schedule.teacher_id == Teacher.id
        ).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
        ).join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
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
            Schedule, Schedule.teacher_id == Teacher.id
        ).filter(
            Schedule.class_id == current_student.class_id,
            Teacher.establishment_id == current_student.establishment_id
        )

    return query.distinct().all()

@app.get("/teachers/{teacher_id}", response_model=TeacherResponse)
def get_teacher(teacher_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")
    query = db.query(Teacher).filter(Teacher.id == teacher_id)
    if role == "admin":
        query = query.filter(Teacher.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        current_teacher = get_current_teacher(payload, db)
        query = query.filter(Teacher.id == current_teacher.id)
    elif role == "parent":
        current_user = get_current_parent(payload, db)
        query = query.join(
            Schedule, Schedule.teacher_id == Teacher.id
        ).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
        ).join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == current_user.parent_id,
            Student.establishment_id == current_user.establishment_id,
            Teacher.establishment_id == current_user.establishment_id,
            SchoolClass.establishment_id == current_user.establishment_id
        )
    elif role == "student":
        current_student = get_current_student(payload, db)
        if current_student.class_id is None:
            raise HTTPException(status_code=404, detail="Teacher not found.")
        query = query.join(Schedule, Schedule.teacher_id == Teacher.id).filter(Schedule.class_id == current_student.class_id, Teacher.establishment_id == current_student.establishment_id)
    teacher = query.first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    return teacher

@app.put("/teachers/{teacher_id}", response_model=TeacherResponse)
def update_teacher(
    teacher_id: int,
    teacher_data: TeacherCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to update teachers."
        )

    teacher = db.query(Teacher).filter(
        Teacher.id == teacher_id
    ).first()

    if teacher is None:
        raise HTTPException(
            status_code=404,
            detail="Teacher not found."
        )

    if current_role == "admin":
        if teacher.establishment_id != current_establishment_id:
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    if teacher_data.establishment_id != teacher.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot move teachers to another establishment."
        )

    teacher.first_name = teacher_data.first_name
    teacher.last_name = teacher_data.last_name
    teacher.email = teacher_data.email

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update teacher. Check for duplicate data."
        )

    db.refresh(teacher)

    return teacher


# =========================
# DELETE - TEACHER
# =========================

@app.delete("/teachers/{teacher_id}")
def delete_teacher(
    teacher_id: int,
    token: str = Depends(security),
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
            detail="You are not allowed to delete teachers."
        )

    teacher = db.query(Teacher).filter(
        Teacher.id == teacher_id
    ).first()

    if teacher is None:
        raise HTTPException(
            status_code=404,
            detail="Teacher not found."
        )

    if current_role == "admin":
        if teacher.establishment_id != payload.get("establishment_id"):
            raise HTTPException(
                status_code=403,
                detail="Access denied."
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


# =========================
# POST - CREATE CLASS
# =========================


# =========================
# POST - CREATE CLASS
# =========================

@app.post("/classes", response_model=SchoolClassResponse, status_code=201)
def create_class(
    school_class: SchoolClassCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to create classes."
        )

    if current_role == "admin":
        if school_class.establishment_id != current_establishment_id:
            raise HTTPException(
                status_code=403,
                detail="You cannot create classes for another establishment."
            )

    establishment = db.query(Establishment).filter(
        Establishment.id == school_class.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Establishment not found."
        )

    new_class = SchoolClass(
        establishment_id=school_class.establishment_id,
        name=school_class.name,
        academic_year=school_class.academic_year
    )

    db.add(new_class)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create class. Check for duplicate data."
        )

    db.refresh(new_class)

    return new_class


# =========================
# GET - ALL CLASSES
# =========================

@app.get("/classes", response_model=list[SchoolClassResponse])
def get_classes(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role == "student":
        current_student = get_current_student(payload, db)
        if current_student.class_id is None:
            return []
        return db.query(SchoolClass).filter(
            SchoolClass.id == current_student.class_id,
            SchoolClass.establishment_id == current_student.establishment_id
        ).all()

    if role == "parent":
        parent_user = get_current_parent(payload, db)
        return db.query(SchoolClass).join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id,
            SchoolClass.establishment_id == parent_user.establishment_id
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
        query = query.filter(SchoolClass.establishment_id == payload.get("establishment_id"))
    return query.all()

@app.get("/classes/{class_id}", response_model=SchoolClassResponse)
def get_class(class_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    query = db.query(SchoolClass).filter(SchoolClass.id == class_id)

    if role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(
            SchoolClass.id == current_student.class_id,
            SchoolClass.establishment_id == current_student.establishment_id
        )
    elif role == "parent":
        parent_user = get_current_parent(payload, db)
        query = query.join(
            Student, Student.class_id == SchoolClass.id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id,
            SchoolClass.establishment_id == parent_user.establishment_id
        ).distinct()
    elif role == "admin":
        query = query.filter(SchoolClass.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = query.join(
            Schedule, Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()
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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to update classes."
        )

    school_class = db.query(SchoolClass).filter(
        SchoolClass.id == class_id
    ).first()

    if school_class is None:
        raise HTTPException(
            status_code=404,
            detail="Class not found."
        )

    if current_role == "admin":
        if school_class.establishment_id != current_establishment_id:
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    if class_data.establishment_id != school_class.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot move classes to another establishment."
        )

    school_class.name = class_data.name
    school_class.academic_year = class_data.academic_year

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update class. Check for duplicate data."
        )

    db.refresh(school_class)

    return school_class


# =========================
# DELETE - CLASS
# =========================

@app.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    token: str = Depends(security),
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
            detail="You are not allowed to delete classes."
        )

    school_class = db.query(SchoolClass).filter(
        SchoolClass.id == class_id
    ).first()

    if school_class is None:
        raise HTTPException(
            status_code=404,
            detail="Class not found."
        )

    if current_role == "admin":
        if school_class.establishment_id != payload.get("establishment_id"):
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    db.delete(school_class)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete class because it is linked to other data."
        )

    return {
        "message": "Class deleted successfully."
    }

# =========================
# POST - CREATE SUBJECT
# =========================


# =========================
# POST - CREATE SUBJECT
# =========================

@app.post("/subjects", response_model=SubjectResponse, status_code=201)
def create_subject(
    subject: SubjectCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to create subjects."
        )

    if current_role == "admin":
        if subject.establishment_id != current_establishment_id:
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    establishment = db.query(Establishment).filter(
        Establishment.id == subject.establishment_id
    ).first()

    if establishment is None:
        raise HTTPException(
            status_code=404,
            detail="Establishment not found."
        )

    new_subject = Subject(
        establishment_id=subject.establishment_id,
        name=subject.name
    )

    db.add(new_subject)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create subject. Check for duplicate data."
        )

    db.refresh(new_subject)

    return new_subject


# =========================
# GET - ALL SUBJECTS
# =========================

@app.get("/subjects", response_model=list[SubjectResponse])
def get_subjects(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role == "student":
        current_student = get_current_student(payload, db)
        if current_student.class_id is None:
            return []
        return db.query(Subject).join(
            Schedule, Schedule.subject_id == Subject.id
        ).filter(
            Schedule.class_id == current_student.class_id,
            Subject.establishment_id == current_student.establishment_id
        ).distinct().all()

    if role == "parent":
        parent_user = get_current_parent(payload, db)
        return db.query(Subject).join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            Student, Student.class_id == Schedule.class_id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id,
            Subject.establishment_id == parent_user.establishment_id
        ).distinct().all()

    if role == "teacher":
        teacher = get_current_teacher(payload, db)
        return db.query(Subject).join(
            Schedule, Schedule.subject_id == Subject.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            Subject.establishment_id == teacher.establishment_id
        ).distinct().all()

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Subject)
    if role == "admin":
        query = query.filter(Subject.establishment_id == payload.get("establishment_id"))
    return query.all()

@app.get("/subjects/{subject_id}", response_model=SubjectResponse)
def get_subject(subject_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    query = db.query(Subject).filter(Subject.id == subject_id)

    if role == "student":
        current_student = get_current_student(payload, db)
        if current_student.class_id is None:
            raise HTTPException(status_code=404, detail="Subject not found.")
        query = query.join(
            Schedule, Schedule.subject_id == Subject.id
        ).filter(
            Schedule.class_id == current_student.class_id,
            Subject.establishment_id == current_student.establishment_id
        )
    elif role == "parent":
        parent_user = get_current_parent(payload, db)
        query = query.join(
            Schedule, Schedule.subject_id == Subject.id
        ).join(
            Student, Student.class_id == Schedule.class_id
        ).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).filter(
            ParentStudent.parent_id == parent_user.parent_id,
            Student.establishment_id == parent_user.establishment_id,
            Subject.establishment_id == parent_user.establishment_id
        )
    elif role == "admin":
        query = query.filter(Subject.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = query.join(
            Schedule, Schedule.subject_id == Subject.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            Subject.establishment_id == teacher.establishment_id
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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    current_role = payload.get("role")
    current_establishment_id = payload.get("establishment_id")

    if current_role not in ["admin", "super_admin"]:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to update subjects."
        )

    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found."
        )

    if current_role == "admin":
        if subject.establishment_id != current_establishment_id:
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    if subject_data.establishment_id != subject.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot move subjects to another establishment."
        )

    subject.name = subject_data.name

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update subject. Check for duplicate data."
        )

    db.refresh(subject)

    return subject


# =========================
# DELETE - SUBJECT
# =========================

@app.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    token: str = Depends(security),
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
            detail="You are not allowed to delete subjects."
        )

    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if subject is None:
        raise HTTPException(
            status_code=404,
            detail="Subject not found."
        )

    if current_role == "admin":
        if subject.establishment_id != payload.get("establishment_id"):
            raise HTTPException(
                status_code=403,
                detail="Access denied."
            )

    db.delete(subject)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to delete subject because it is linked to other data."
        )

    return {
        "message": "Subject deleted successfully."
    }

# =========================
# PARENTS
# =========================


# =========================
# CREATE PARENT
# =========================


# =========================
# CREATE PARENT
# =========================

@app.post(
    "/parents",
    response_model=ParentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_parent(
    parent: ParentCreate,
    token: str = Depends(security),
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
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to create parent. Check the submitted data."
        )

    db.refresh(new_parent)
    return new_parent


# =========================
# GET ALL PARENTS
# =========================

@app.get("/parents", response_model=list[ParentResponse])
def get_parents(
    token: str = Depends(security),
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
        establishment_id = payload.get("establishment_id")
        query = query.filter(Parent.establishment_id == establishment_id)

    return query.all()


# =========================
# GET PARENT BY ID
# =========================

@app.get("/parents/{parent_id}", response_model=ParentResponse)
def get_parent(
    parent_id: int,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent).filter(Parent.id == parent_id)

    if role == "admin":
        establishment_id = payload.get("establishment_id")
        query = query.filter(Parent.establishment_id == establishment_id)

    parent = query.first()

    if parent is None:
        raise HTTPException(status_code=404, detail="Parent not found.")

    return parent


# =========================
# UPDATE PARENT
# =========================

@app.put("/parents/{parent_id}", response_model=ParentResponse)
def update_parent(
    parent_id: int,
    parent_data: ParentCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent).filter(Parent.id == parent_id)

    if role == "admin":
        establishment_id = payload.get("establishment_id")
        query = query.filter(Parent.establishment_id == establishment_id)

    parent = query.first()

    if parent is None:
        raise HTTPException(status_code=404, detail="Parent not found.")

    if parent_data.establishment_id != parent.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="A parent cannot be moved to another establishment."
        )

    for key, value in parent_data.model_dump().items():
        setattr(parent, key, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to update parent. Check the submitted data."
        )

    db.refresh(parent)
    return parent


# =========================
# DELETE PARENT
# =========================

@app.delete("/parents/{parent_id}")
def delete_parent(
    parent_id: int,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Parent).filter(Parent.id == parent_id)

    if role == "admin":
        establishment_id = payload.get("establishment_id")
        query = query.filter(Parent.establishment_id == establishment_id)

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

    return {"message": "Parent deleted successfully"}

# =========================
# LINK PARENT TO STUDENT
# =========================

@app.post(
    "/parent-students",
    response_model=ParentStudentResponse,
    status_code=status.HTTP_201_CREATED
)
def link_parent_to_student(
    data: ParentStudentCreate,
    token: str = Depends(security),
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

    if role == "admin":
        establishment_id = payload.get("establishment_id")

        if parent.establishment_id != establishment_id:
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
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to link parent and student."
        )

    db.refresh(new_link)
    return new_link

# =========================
# GET MY CHILDREN (PARENT)
# =========================

@app.get("/my-children", response_model=list[StudentResponse])
def get_my_children(
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    if payload.get("role") != "parent":
        raise HTTPException(
            status_code=403,
            detail="Parent access required."
        )

    user_id = payload.get("sub")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token."
        )

    current_user = db.query(User).filter(
        User.id == int(user_id),
        User.role == "parent",
        User.is_active == True
    ).first()

    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="Parent account not found or inactive."
        )

    if current_user.parent_id is None:
        raise HTTPException(
            status_code=404,
            detail="No parent record linked to this account."
        )

    children = db.query(Student).join(
        ParentStudent,
        ParentStudent.student_id == Student.id
    ).filter(
        ParentStudent.parent_id == current_user.parent_id,
        Student.establishment_id == current_user.establishment_id
    ).all()

    return children

# =========================
# TEACHER TEACHING-SCOPE HELPERS
# =========================

def teacher_teaches_student_subject(
    db: Session, teacher: Teacher, student: Student, subject_id: int
) -> bool:
    if student.class_id is None or student.establishment_id != teacher.establishment_id:
        return False

    return db.query(Schedule).join(
        SchoolClass, Schedule.class_id == SchoolClass.id
    ).filter(
        Schedule.teacher_id == teacher.id,
        Schedule.class_id == student.class_id,
        Schedule.subject_id == subject_id,
        SchoolClass.establishment_id == teacher.establishment_id
    ).first() is not None


def teacher_teaches_student_class(
    db: Session, teacher: Teacher, student: Student
) -> bool:
    if student.class_id is None or student.establishment_id != teacher.establishment_id:
        return False

    return db.query(Schedule).join(
        SchoolClass, Schedule.class_id == SchoolClass.id
    ).filter(
        Schedule.teacher_id == teacher.id,
        Schedule.class_id == student.class_id,
        SchoolClass.establishment_id == teacher.establishment_id
    ).first() is not None


# =========================
# GRADES
# =========================

@app.post("/grades", response_model=GradeResponse)
def create_grade(
    grade: GradeCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None

    student_query = db.query(Student).filter(Student.id == grade.student_id)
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
        raise HTTPException(status_code=404, detail="Subject not found in this establishment.")

    if role == "teacher":
        if not teacher_teaches_student_subject(db, teacher, student, grade.subject_id):
            raise HTTPException(
                status_code=403,
                detail="You can only add grades for students and subjects assigned to you."
            )
        teacher_id = teacher.id
    else:
        teacher_id = grade.teacher_id
        if teacher_id is not None and db.query(Teacher).filter(
            Teacher.id == teacher_id,
            Teacher.establishment_id == student.establishment_id
        ).first() is None:
            raise HTTPException(status_code=404, detail="Teacher not found in this establishment.")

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
def get_grades(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Grade).join(Student, Grade.student_id == Student.id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "parent":
        user = db.query(User).filter(User.id == int(payload.get("sub")), User.role == "parent", User.is_active.is_(True)).first()
        if user is None or user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not found or not linked.")
        query = query.join(ParentStudent, ParentStudent.student_id == Student.id).filter(
            ParentStudent.parent_id == user.parent_id,
            Student.establishment_id == user.establishment_id
        )
    elif role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Grade.student_id == current_student.id)
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = query.filter(
            Grade.teacher_id == teacher.id,
            Student.establishment_id == teacher.establishment_id
        )
    return query.all()


@app.get("/grades/{grade_id}", response_model=GradeResponse)
def get_grade(grade_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Grade).join(Student, Grade.student_id == Student.id).filter(Grade.id == grade_id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "parent":
        user = db.query(User).filter(User.id == int(payload.get("sub")), User.role == "parent", User.is_active.is_(True)).first()
        if user is None or user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not found or not linked.")
        query = query.join(ParentStudent, ParentStudent.student_id == Student.id).filter(
            ParentStudent.parent_id == user.parent_id,
            Student.establishment_id == user.establishment_id
        )
    elif role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Grade.student_id == current_student.id)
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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None
    query = db.query(Grade).join(Student, Grade.student_id == Student.id).filter(Grade.id == grade_id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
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
            db, teacher, original_student, existing_grade.subject_id
        ):
            raise HTTPException(status_code=403, detail="You are not assigned to this student's class and subject.")

    student_query = db.query(Student).filter(Student.id == grade_data.student_id)
    if role == "admin":
        original_student = db.query(Student).filter(Student.id == existing_grade.student_id).first()
        if original_student is None:
            raise HTTPException(status_code=404, detail="Student not found.")
        student_query = student_query.filter(Student.establishment_id == original_student.establishment_id)
    elif role == "teacher":
        student_query = student_query.filter(Student.establishment_id == teacher.establishment_id)

    student = student_query.first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found in the permitted establishment.")

    subject = db.query(Subject).filter(
        Subject.id == grade_data.subject_id,
        Subject.establishment_id == student.establishment_id
    ).first()
    if subject is None:
        raise HTTPException(status_code=404, detail="Subject not found in this establishment.")

    if role == "teacher":
        if not teacher_teaches_student_subject(db, teacher, student, grade_data.subject_id):
            raise HTTPException(status_code=403, detail="You can only update grades for your assigned students and subjects.")
        teacher_id = teacher.id
    else:
        teacher_id = grade_data.teacher_id
        if teacher_id is not None and db.query(Teacher).filter(
            Teacher.id == teacher_id,
            Teacher.establishment_id == student.establishment_id
        ).first() is None:
            raise HTTPException(status_code=404, detail="Teacher not found in this establishment.")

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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Grade).join(Student, Grade.student_id == Student.id).filter(Grade.id == grade_id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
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
            db, teacher, grade_student, grade.subject_id
        ):
            raise HTTPException(status_code=403, detail="You are not assigned to this student's class and subject.")
    db.delete(grade)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete grade.")
    return {"message": "Grade deleted successfully"}


# =========================
# ATTENDANCE
# =========================

@app.post("/attendance", response_model=AttendanceResponse, status_code=201)
def create_attendance(
    attendance: AttendanceCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None
    student_query = db.query(Student).filter(Student.id == attendance.student_id)
    if role == "admin":
        student_query = student_query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        student_query = student_query.filter(Student.establishment_id == teacher.establishment_id)
    student = student_query.first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    if role == "teacher" and not teacher_teaches_student_class(db, teacher, student):
        raise HTTPException(status_code=403, detail="You can only record attendance for students in your assigned classes.")

    new_attendance = Attendance(**attendance.model_dump())
    db.add(new_attendance)
    try:
        db.commit()
        db.refresh(new_attendance)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create attendance.")
    return new_attendance


@app.get("/attendance", response_model=list[AttendanceResponse])
def get_attendance(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Attendance).join(Student, Attendance.student_id == Student.id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "parent":
        user = db.query(User).filter(User.id == int(payload.get("sub")), User.role == "parent", User.is_active.is_(True)).first()
        if user is None or user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not linked to a parent record.")
        query = query.join(ParentStudent, ParentStudent.student_id == Student.id).filter(
            ParentStudent.parent_id == user.parent_id,
            Student.establishment_id == user.establishment_id
        )
    elif role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Attendance.student_id == current_student.id)
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        taught_class_ids = db.query(Schedule.class_id).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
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
def get_attendance_by_id(attendance_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Attendance).join(Student, Attendance.student_id == Student.id).filter(Attendance.id == attendance_id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "parent":
        user = db.query(User).filter(User.id == int(payload.get("sub")), User.role == "parent", User.is_active.is_(True)).first()
        if user is None or user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not linked to a parent record.")
        query = query.join(ParentStudent, ParentStudent.student_id == Student.id).filter(
            ParentStudent.parent_id == user.parent_id,
            Student.establishment_id == user.establishment_id
        )
    elif role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Attendance.student_id == current_student.id)
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        taught_class_ids = db.query(Schedule.class_id).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None
    attendance_query = db.query(Attendance).join(
        Student, Attendance.student_id == Student.id
    ).filter(Attendance.id == attendance_id)
    if role == "admin":
        attendance_query = attendance_query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        attendance_query = attendance_query.filter(Student.establishment_id == teacher.establishment_id)

    existing_attendance = attendance_query.first()
    if existing_attendance is None:
        raise HTTPException(status_code=404, detail="Attendance not found.")

    student_query = db.query(Student).filter(Student.id == attendance_data.student_id)
    if role == "admin":
        original_student = db.query(Student).filter(Student.id == existing_attendance.student_id).first()
        if original_student is None:
            raise HTTPException(status_code=404, detail="Student not found.")
        student_query = student_query.filter(Student.establishment_id == original_student.establishment_id)
    elif role == "teacher":
        student_query = student_query.filter(Student.establishment_id == teacher.establishment_id)

    student = student_query.first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found in the permitted establishment.")

    if role == "teacher":
        original_student = db.query(Student).filter(Student.id == existing_attendance.student_id).first()
        if original_student is None or not teacher_teaches_student_class(db, teacher, original_student):
            raise HTTPException(status_code=403, detail="You cannot update attendance outside your assigned classes.")
        if not teacher_teaches_student_class(db, teacher, student):
            raise HTTPException(status_code=403, detail="You can only record attendance for students in your assigned classes.")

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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Attendance).join(Student, Attendance.student_id == Student.id).filter(Attendance.id == attendance_id)
    if role == "admin":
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
    attendance = query.first()
    if attendance is None:
        raise HTTPException(status_code=404, detail="Attendance not found.")
    db.delete(attendance)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete attendance.")
    return {"message": "Attendance deleted successfully"}


# =========================
# SCHEDULES
# =========================


# =========================
# SCHEDULES
# =========================



# =========================
# SCHEDULES
# =========================

@app.post("/schedules", response_model=ScheduleResponse, status_code=201)
def create_schedule(
    schedule: ScheduleCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    establishment_id = payload.get("establishment_id")

    class_query = db.query(SchoolClass).filter(
        SchoolClass.id == schedule.class_id
    )

    if role == "admin":
        class_query = class_query.filter(
            SchoolClass.establishment_id == establishment_id
        )

    class_item = class_query.first()

    if not class_item:
        raise HTTPException(status_code=404, detail="Class not found.")

    target_establishment_id = class_item.establishment_id

    subject = db.query(Subject).filter(
        Subject.id == schedule.subject_id,
        Subject.establishment_id == target_establishment_id
    ).first()

    if not subject:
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

    # Validate class and teacher conflicts even when no teacher is assigned.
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
def get_schedules(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")
    query = db.query(Schedule).join(SchoolClass, Schedule.class_id == SchoolClass.id)
    if role == "admin":
        query = query.filter(SchoolClass.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        current_teacher = get_current_teacher(payload, db)
        query = query.filter(Schedule.teacher_id == current_teacher.id)
    elif role == "parent":
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token.")
        current_user = db.query(User).filter(User.id == int(user_id), User.role == "parent", User.is_active.is_(True)).first()
        if current_user is None or current_user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not linked to a parent record.")
        query = query.join(Student, Student.class_id == SchoolClass.id).join(ParentStudent, ParentStudent.student_id == Student.id).filter(ParentStudent.parent_id == current_user.parent_id, Student.establishment_id == current_user.establishment_id)
    elif role == "student":
        current_student = get_current_student(payload, db)
        if current_student.class_id is None:
            return []
        query = query.filter(Schedule.class_id == current_student.class_id, SchoolClass.establishment_id == current_student.establishment_id)
    return query.distinct().all()

@app.get("/schedules/{schedule_id}", response_model=ScheduleResponse)
def get_schedule(schedule_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")
    query = db.query(Schedule).join(SchoolClass, Schedule.class_id == SchoolClass.id).filter(Schedule.id == schedule_id)
    if role == "admin":
        query = query.filter(SchoolClass.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        current_teacher = get_current_teacher(payload, db)
        query = query.filter(Schedule.teacher_id == current_teacher.id)
    elif role == "parent":
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token.")
        current_user = db.query(User).filter(User.id == int(user_id), User.role == "parent", User.is_active.is_(True)).first()
        if current_user is None or current_user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not linked to a parent record.")
        query = query.join(Student, Student.class_id == SchoolClass.id).join(ParentStudent, ParentStudent.student_id == Student.id).filter(ParentStudent.parent_id == current_user.parent_id, Student.establishment_id == current_user.establishment_id)
    elif role == "student":
        current_student = get_current_student(payload, db)
        if current_student.class_id is None:
            raise HTTPException(status_code=404, detail="Schedule not found.")
        query = query.filter(Schedule.class_id == current_student.class_id, SchoolClass.establishment_id == current_student.establishment_id)
    schedule = query.first()
    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    return schedule

@app.put("/schedules/{schedule_id}", response_model=ScheduleResponse)
def update_schedule(
    schedule_id: int,
    schedule_data: ScheduleCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    establishment_id = payload.get("establishment_id")

    schedule_query = db.query(Schedule).join(
        SchoolClass,
        Schedule.class_id == SchoolClass.id
    ).filter(
        Schedule.id == schedule_id
    )

    if role == "admin":
        schedule_query = schedule_query.filter(
            SchoolClass.establishment_id == establishment_id
        )

    existing_schedule = schedule_query.first()

    if not existing_schedule:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    original_class = db.query(SchoolClass).filter(
        SchoolClass.id == existing_schedule.class_id
    ).first()

    if not original_class:
        raise HTTPException(status_code=404, detail="Class not found.")

    target_establishment_id = original_class.establishment_id

    class_item = db.query(SchoolClass).filter(
        SchoolClass.id == schedule_data.class_id,
        SchoolClass.establishment_id == target_establishment_id
    ).first()

    if not class_item:
        raise HTTPException(
            status_code=404,
            detail="Class not found in the same establishment."
        )

    subject = db.query(Subject).filter(
        Subject.id == schedule_data.subject_id,
        Subject.establishment_id == target_establishment_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Subject not found in this establishment."
        )

    if schedule_data.teacher_id is not None:
        teacher = db.query(Teacher).filter(
            Teacher.id == schedule_data.teacher_id,
            Teacher.establishment_id == target_establishment_id
        ).first()

        if not teacher:
            raise HTTPException(
                status_code=404,
                detail="Teacher not found in this establishment."
            )

    # Validation obligatoire, même si aucun enseignant n'est affecté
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
    token: str = Depends(security),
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
        establishment_id = payload.get("establishment_id")

        query = query.filter(
            SchoolClass.establishment_id == establishment_id
        )

    schedule = query.first()

    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    db.delete(schedule)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete schedule.")

    return {"message": "Schedule deleted successfully"}



# =========================
# FEES
# =========================





# =========================
# FEES
# =========================

@app.post("/fees", response_model=FeeResponse, status_code=201)
def create_fee(
    fee: FeeCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    establishment_id = fee.establishment_id

    if role == "admin":
        if establishment_id != payload.get("establishment_id"):
            raise HTTPException(
                status_code=403,
                detail="Access denied to this establishment."
            )

    establishment = db.query(Establishment).filter(
        Establishment.id == establishment_id
    ).first()

    if not establishment:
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
def get_fees(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee)
    if role == "admin":
        query = query.filter(Fee.establishment_id == payload.get("establishment_id"))
    return query.all()

@app.get("/fees/{fee_id}", response_model=FeeResponse)
def get_fee(fee_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee).filter(Fee.id == fee_id)
    if role == "admin":
        query = query.filter(Fee.establishment_id == payload.get("establishment_id"))
    fee = query.first()
    if fee is None:
        raise HTTPException(status_code=404, detail="Fee not found.")
    return fee

@app.put("/fees/{fee_id}", response_model=FeeResponse)
def update_fee(
    fee_id: int,
    fee_data: FeeCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee).filter(
        Fee.id == fee_id
    )

    if role == "admin":
        establishment_id = payload.get("establishment_id")

        query = query.filter(
            Fee.establishment_id == establishment_id
        )

    fee = query.first()

    if not fee:
        raise HTTPException(status_code=404, detail="Fee not found.")

    if fee_data.establishment_id != fee.establishment_id:
        raise HTTPException(
            status_code=403,
            detail="Cannot move a fee to another establishment."
        )

    establishment = db.query(Establishment).filter(
        Establishment.id == fee_data.establishment_id
    ).first()

    if not establishment:
        raise HTTPException(status_code=404, detail="Establishment not found.")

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
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Fee).filter(
        Fee.id == fee_id
    )

    if role == "admin":
        establishment_id = payload.get("establishment_id")

        query = query.filter(
            Fee.establishment_id == establishment_id
        )

    fee = query.first()

    if not fee:
        raise HTTPException(status_code=404, detail="Fee not found.")

    db.delete(fee)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete fee.")

    return {"message": "Fee deleted successfully"}


# =========================
# PAYMENTS
# =========================


# =========================
# CREATE PAYMENT
# =========================


# =========================
# PAYMENTS
# =========================


# =========================
# CREATE PAYMENT
# =========================

@app.post("/payments", response_model=PaymentResponse, status_code=201)
def create_payment(
    payment: PaymentCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    establishment_id = payload.get("establishment_id")

    student_query = db.query(Student).filter(
        Student.id == payment.student_id
    )

    if role == "admin":
        student_query = student_query.filter(
            Student.establishment_id == establishment_id
        )

    student = student_query.first()

    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    target_establishment_id = student.establishment_id

    fee = db.query(Fee).filter(
        Fee.id == payment.fee_id,
        Fee.establishment_id == target_establishment_id
    ).first()

    if not fee:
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


# =========================
# GET ALL PAYMENTS
# =========================

@app.get("/payments", response_model=list[PaymentResponse])
def get_payments(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student"]:
        raise HTTPException(status_code=403, detail="Access denied.")
    query = db.query(Payment).join(Student, Payment.student_id == Student.id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "parent":
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token.")
        current_user = db.query(User).filter(User.id == int(user_id), User.role == "parent", User.is_active.is_(True)).first()
        if current_user is None or current_user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not linked to a parent record.")
        query = query.join(ParentStudent, ParentStudent.student_id == Student.id).filter(ParentStudent.parent_id == current_user.parent_id, Student.establishment_id == current_user.establishment_id)
    elif role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Payment.student_id == current_student.id)
    return query.all()

@app.get("/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(payment_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    role = payload.get("role")
    if role not in ["admin", "super_admin", "parent", "student"]:
        raise HTTPException(status_code=403, detail="Access denied.")
    query = db.query(Payment).join(Student, Payment.student_id == Student.id).filter(Payment.id == payment_id)
    if role == "admin":
        query = query.filter(Student.establishment_id == payload.get("establishment_id"))
    elif role == "parent":
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token.")
        current_user = db.query(User).filter(User.id == int(user_id), User.role == "parent", User.is_active.is_(True)).first()
        if current_user is None or current_user.parent_id is None:
            raise HTTPException(status_code=403, detail="Parent account not linked to a parent record.")
        query = query.join(ParentStudent, ParentStudent.student_id == Student.id).filter(ParentStudent.parent_id == current_user.parent_id, Student.establishment_id == current_user.establishment_id)
    elif role == "student":
        current_student = get_current_student(payload, db)
        query = query.filter(Payment.student_id == current_student.id)
    payment = query.first()
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found.")
    return payment

@app.put("/payments/{payment_id}", response_model=PaymentResponse)
def update_payment(
    payment_id: int,
    payment_data: PaymentCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    establishment_id = payload.get("establishment_id")

    payment_query = db.query(Payment).join(
        Student, Payment.student_id == Student.id
    ).filter(
        Payment.id == payment_id
    )

    if role == "admin":
        payment_query = payment_query.filter(
            Student.establishment_id == establishment_id
        )

    existing_payment = payment_query.first()

    if not existing_payment:
        raise HTTPException(status_code=404, detail="Payment not found.")

    original_student = db.query(Student).filter(
        Student.id == existing_payment.student_id
    ).first()

    if not original_student:
        raise HTTPException(status_code=404, detail="Student not found.")

    target_establishment_id = original_student.establishment_id

    student = db.query(Student).filter(
        Student.id == payment_data.student_id,
        Student.establishment_id == target_establishment_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found in the same establishment."
        )

    fee = db.query(Fee).filter(
        Fee.id == payment_data.fee_id,
        Fee.establishment_id == target_establishment_id
    ).first()

    if not fee:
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


# =========================
# DELETE PAYMENT
# =========================

@app.delete("/payments/{payment_id}")
def delete_payment(
    payment_id: int,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)

    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    role = payload.get("role")

    if role not in ["admin", "super_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required.")

    query = db.query(Payment).join(
        Student, Payment.student_id == Student.id
    ).filter(
        Payment.id == payment_id
    )

    if role == "admin":
        establishment_id = payload.get("establishment_id")

        query = query.filter(
            Student.establishment_id == establishment_id
        )

    payment = query.first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found.")

    db.delete(payment)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete payment.")

    return {"message": "Payment deleted successfully"}

# =========================
# HOMEWORKS
# =========================

def _homework_class_query(payload: dict, db: Session):
    """Return class IDs visible to the authenticated role."""
    role = payload.get("role")

    if role == "super_admin":
        return db.query(SchoolClass.id)

    if role == "admin":
        return db.query(SchoolClass.id).filter(
            SchoolClass.establishment_id == payload.get("establishment_id")
        )

    if role == "teacher":
        teacher = get_current_teacher(payload, db)
        return db.query(Schedule.class_id).join(
            SchoolClass, Schedule.class_id == SchoolClass.id
        ).filter(
            Schedule.teacher_id == teacher.id,
            SchoolClass.establishment_id == teacher.establishment_id
        ).distinct()

    if role == "student":
        student = get_current_student(payload, db)

        if student.class_id is None:
            return db.query(SchoolClass.id).filter(False)

        return db.query(SchoolClass.id).filter(
            SchoolClass.id == student.class_id,
            SchoolClass.establishment_id == student.establishment_id
        )

    if role == "parent":
        user = get_current_parent(payload, db)
        return db.query(Student.class_id).join(
            ParentStudent, ParentStudent.student_id == Student.id
        ).join(
            SchoolClass, SchoolClass.id == Student.class_id
        ).filter(
            ParentStudent.parent_id == user.parent_id,
            Student.establishment_id == user.establishment_id,
            SchoolClass.establishment_id == user.establishment_id,
            Student.class_id.isnot(None)
        ).distinct()

    raise HTTPException(status_code=403, detail="Access denied.")


def _teacher_has_class_subject(db: Session, teacher: Teacher, class_id: int, subject_id: int) -> bool:
    return db.query(Schedule).join(
        SchoolClass, Schedule.class_id == SchoolClass.id
    ).join(
        Subject, Schedule.subject_id == Subject.id
    ).filter(
        Schedule.teacher_id == teacher.id,
        Schedule.class_id == class_id,
        Schedule.subject_id == subject_id,
        SchoolClass.establishment_id == teacher.establishment_id,
        Subject.establishment_id == teacher.establishment_id
    ).first() is not None


@app.post("/homeworks", response_model=HomeworkResponse, status_code=201)
def create_homework(
    homework_data: HomeworkCreate,
    token: str = Depends(security),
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

    if role == "admin" and school_class.establishment_id != payload.get("establishment_id"):
        raise HTTPException(status_code=403, detail="You cannot publish homework for another establishment.")

    subject = db.query(Subject).filter(
        Subject.id == homework_data.subject_id,
        Subject.establishment_id == school_class.establishment_id
    ).first()
    if subject is None:
        raise HTTPException(status_code=404, detail="Subject not found in this establishment.")

    if role == "teacher":
        teacher = get_current_teacher(payload, db)
        if teacher.establishment_id != school_class.establishment_id or not _teacher_has_class_subject(
            db, teacher, school_class.id, subject.id
        ):
            raise HTTPException(status_code=403, detail="You are not assigned to this class and subject.")
        teacher_id = teacher.id
    else:
        teacher_id = None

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
        raise HTTPException(status_code=409, detail="Could not create homework.")
    return new_homework


@app.get("/homeworks", response_model=list[HomeworkResponse])
def get_homeworks(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher", "student", "parent"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Homework)

    if role == "admin":
        query = query.filter(Homework.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Homework.class_id)
                & (Schedule.subject_id == Homework.subject_id)
            )
            .join(
                SchoolClass,
                SchoolClass.id == Homework.class_id
            )
            .join(
                Subject,
                Subject.id == Homework.subject_id
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Homework.establishment_id == teacher.establishment_id,
                SchoolClass.establishment_id == teacher.establishment_id,
                Subject.establishment_id == teacher.establishment_id
            )
            .distinct()
        )
    elif role in ["student", "parent"]:
        query = query.filter(
            Homework.class_id.in_(_homework_class_query(payload, db)),
            Homework.establishment_id == payload.get("establishment_id")
        )

    return query.order_by(Homework.deadline.asc()).all()

@app.get("/homeworks/{homework_id}", response_model=HomeworkResponse)
def get_homework(homework_id: int, token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher", "student", "parent"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Homework).filter(Homework.id == homework_id)

    if role == "admin":
        query = query.filter(Homework.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Homework.class_id)
                & (Schedule.subject_id == Homework.subject_id)
            )
            .join(
                SchoolClass,
                SchoolClass.id == Homework.class_id
            )
            .join(
                Subject,
                Subject.id == Homework.subject_id
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Homework.establishment_id == teacher.establishment_id,
                SchoolClass.establishment_id == teacher.establishment_id,
                Subject.establishment_id == teacher.establishment_id
            )
            .distinct()
        )
    elif role in ["student", "parent"]:
        query = query.filter(
            Homework.class_id.in_(_homework_class_query(payload, db)),
            Homework.establishment_id == payload.get("establishment_id")
        )

    homework = query.first()
    if homework is None:
        raise HTTPException(status_code=404, detail="Homework not found.")
    return homework

@app.put("/homeworks/{homework_id}", response_model=HomeworkResponse)
def update_homework(
    homework_id: int,
    homework_data: HomeworkCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    teacher = get_current_teacher(payload, db) if role == "teacher" else None
    query = db.query(Homework).filter(Homework.id == homework_id)

    if role == "admin":
        query = query.filter(Homework.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Homework.class_id)
                & (Schedule.subject_id == Homework.subject_id)
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Homework.establishment_id == teacher.establishment_id
            )
            .distinct()
        )

    homework = query.first()
    if homework is None:
        raise HTTPException(status_code=404, detail="Homework not found.")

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

    try:
        db.commit()
        db.refresh(homework)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update homework.")

    return homework

@app.delete("/homeworks/{homework_id}")
def delete_homework(
    homework_id: int,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Homework).filter(Homework.id == homework_id)

    if role == "admin":
        query = query.filter(Homework.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Homework.class_id)
                & (Schedule.subject_id == Homework.subject_id)
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Homework.establishment_id == teacher.establishment_id
            )
            .distinct()
        )

    homework = query.first()
    if homework is None:
        raise HTTPException(status_code=404, detail="Homework not found.")

    db.delete(homework)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete homework.")

    return {"message": "Homework deleted successfully."}

@app.post("/assessments", response_model=AssessmentResponse, status_code=201)
def create_assessment(
    assessment_data: AssessmentCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")
    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    allowed_types = ["control", "exam", "oral"]
    if assessment_data.assessment_type.lower() not in allowed_types:
        raise HTTPException(status_code=400, detail="assessment_type must be control, exam or oral.")

    school_class = db.query(SchoolClass).filter(SchoolClass.id == assessment_data.class_id).first()
    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    if role == "admin" and school_class.establishment_id != payload.get("establishment_id"):
        raise HTTPException(status_code=403, detail="You cannot schedule an assessment for another establishment.")

    subject = db.query(Subject).filter(
        Subject.id == assessment_data.subject_id,
        Subject.establishment_id == school_class.establishment_id
    ).first()
    if subject is None:
        raise HTTPException(status_code=404, detail="Subject not found in this establishment.")

    if role == "teacher":
        teacher = get_current_teacher(payload, db)
        if teacher.establishment_id != school_class.establishment_id or not _teacher_has_class_subject(
            db, teacher, school_class.id, subject.id
        ):
            raise HTTPException(status_code=403, detail="You are not assigned to this class and subject.")
        teacher_id = teacher.id
    else:
        teacher_id = None

    new_assessment = Assessment(
        establishment_id=school_class.establishment_id,
        class_id=school_class.id,
        subject_id=subject.id,
        teacher_id=teacher_id,
        title=assessment_data.title,
        assessment_type=assessment_data.assessment_type.lower(),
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
        raise HTTPException(status_code=409, detail="Could not create assessment.")
    return new_assessment


@app.get("/assessments", response_model=list[AssessmentResponse])
def get_assessments(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher", "student", "parent"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Assessment)

    if role == "admin":
        query = query.filter(Assessment.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Assessment.class_id)
                & (Schedule.subject_id == Assessment.subject_id)
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Assessment.establishment_id == teacher.establishment_id
            )
            .distinct()
        )
    elif role in ["student", "parent"]:
        query = query.filter(
            Assessment.class_id.in_(_homework_class_query(payload, db)),
            Assessment.establishment_id == payload.get("establishment_id")
        )

    return query.order_by(Assessment.scheduled_at.asc()).all()

@app.get("/assessments/{assessment_id}", response_model=AssessmentResponse)
def get_assessment(
    assessment_id: int,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher", "student", "parent"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Assessment).filter(Assessment.id == assessment_id)

    if role == "admin":
        query = query.filter(Assessment.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Assessment.class_id)
                & (Schedule.subject_id == Assessment.subject_id)
            )
            .join(
                SchoolClass,
                SchoolClass.id == Assessment.class_id
            )
            .join(
                Subject,
                Subject.id == Assessment.subject_id
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Assessment.establishment_id == teacher.establishment_id,
                SchoolClass.establishment_id == teacher.establishment_id,
                Subject.establishment_id == teacher.establishment_id
            )
            .distinct()
        )
    elif role in ["student", "parent"]:
        query = query.filter(
            Assessment.class_id.in_(_homework_class_query(payload, db)),
            Assessment.establishment_id == payload.get("establishment_id")
        )

    assessment = query.first()
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    return assessment

@app.put("/assessments/{assessment_id}", response_model=AssessmentResponse)
def update_assessment(
    assessment_id: int,
    assessment_data: AssessmentCreate,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    if assessment_data.assessment_type.lower() not in ["control", "exam", "oral"]:
        raise HTTPException(
            status_code=400,
            detail="assessment_type must be control, exam or oral."
        )

    teacher = get_current_teacher(payload, db) if role == "teacher" else None
    query = db.query(Assessment).filter(Assessment.id == assessment_id)

    if role == "admin":
        query = query.filter(Assessment.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Assessment.class_id)
                & (Schedule.subject_id == Assessment.subject_id)
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Assessment.establishment_id == teacher.establishment_id
            )
            .distinct()
        )

    assessment = query.first()
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")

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
    assessment.assessment_type = assessment_data.assessment_type.lower()
    assessment.scheduled_at = assessment_data.scheduled_at
    assessment.duration_minutes = assessment_data.duration_minutes
    assessment.description = assessment_data.description

    try:
        db.commit()
        db.refresh(assessment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update assessment.")

    return assessment

@app.delete("/assessments/{assessment_id}")
def delete_assessment(
    assessment_id: int,
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    if role not in ["admin", "super_admin", "teacher"]:
        raise HTTPException(status_code=403, detail="Access denied.")

    query = db.query(Assessment).filter(Assessment.id == assessment_id)

    if role == "admin":
        query = query.filter(Assessment.establishment_id == payload.get("establishment_id"))
    elif role == "teacher":
        teacher = get_current_teacher(payload, db)
        query = (
            query.join(
                Schedule,
                (Schedule.class_id == Assessment.class_id)
                & (Schedule.subject_id == Assessment.subject_id)
            )
            .filter(
                Schedule.teacher_id == teacher.id,
                Assessment.establishment_id == teacher.establishment_id
            )
            .distinct()
        )

    assessment = query.first()
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    db.delete(assessment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not delete assessment.")

    return {"message": "Assessment deleted successfully."}

@app.get("/calendar")
def get_calendar_events(
    token: str = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Return calendar events visible to the authenticated user:
    weekly schedules, homework deadlines and assessments.
    """
    payload = get_authenticated_payload(token, db)
    role = payload.get("role")

    allowed_roles = ["admin", "super_admin", "teacher", "student", "parent"]
    if role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Access denied.")

    visible_class_ids = None
    current_teacher = None

    if role == "teacher":
        current_teacher = get_current_teacher(payload, db)
    elif role in ["student", "parent"]:
        visible_class_ids = _homework_class_query(payload, db)

    events = []

    # ----- Weekly class schedules -----
    schedule_query = (
        db.query(Schedule, SchoolClass, Subject, Teacher)
        .join(SchoolClass, Schedule.class_id == SchoolClass.id)
        .join(Subject, Schedule.subject_id == Subject.id)
        .outerjoin(Teacher, Schedule.teacher_id == Teacher.id)
    )

    if role == "admin":
        schedule_query = schedule_query.filter(
            SchoolClass.establishment_id == payload.get("establishment_id"),
            Subject.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        schedule_query = schedule_query.filter(
            Schedule.teacher_id == current_teacher.id,
            SchoolClass.establishment_id == current_teacher.establishment_id,
            Subject.establishment_id == current_teacher.establishment_id
        )

    elif role in ["student", "parent"]:
        schedule_query = schedule_query.filter(
            Schedule.class_id.in_(visible_class_ids),
            SchoolClass.establishment_id == payload.get("establishment_id"),
            Subject.establishment_id == payload.get("establishment_id")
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
                f"{teacher.first_name} {teacher.last_name}" if teacher else None
            )
        })

    # ----- Homework deadlines -----
    homework_query = (
        db.query(Homework, SchoolClass, Subject, Teacher)
        .join(SchoolClass, Homework.class_id == SchoolClass.id)
        .join(Subject, Homework.subject_id == Subject.id)
        .outerjoin(Teacher, Homework.teacher_id == Teacher.id)
    )

    if role == "admin":
        homework_query = homework_query.filter(
            Homework.establishment_id == payload.get("establishment_id"),
            SchoolClass.establishment_id == payload.get("establishment_id"),
            Subject.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        homework_query = (
            homework_query.join(
                Schedule,
                (Schedule.class_id == Homework.class_id)
                & (Schedule.subject_id == Homework.subject_id)
            )
            .filter(
                Schedule.teacher_id == current_teacher.id,
                Homework.establishment_id == current_teacher.establishment_id,
                SchoolClass.establishment_id == current_teacher.establishment_id,
                Subject.establishment_id == current_teacher.establishment_id
            )
            .distinct()
        )

    elif role in ["student", "parent"]:
        homework_query = homework_query.filter(
            Homework.class_id.in_(visible_class_ids),
            Homework.establishment_id == payload.get("establishment_id"),
            SchoolClass.establishment_id == payload.get("establishment_id"),
            Subject.establishment_id == payload.get("establishment_id")
        )

    for homework, school_class, subject, teacher in homework_query.all():
        events.append({
            "event_id": f"homework-{homework.id}",
            "event_type": "homework",
            "title": homework.title,
            "event_date": (
                homework.deadline.isoformat() if homework.deadline else None
            ),
            "deadline": (
                homework.deadline.isoformat() if homework.deadline else None
            ),
            "instructions": homework.instructions,
            "assigned_at": (
                homework.assigned_at.isoformat() if homework.assigned_at else None
            ),
            "class_id": school_class.id,
            "class_name": school_class.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
            "teacher_id": teacher.id if teacher else None,
            "teacher_name": (
                f"{teacher.first_name} {teacher.last_name}" if teacher else None
            )
        })

    # ----- Controls, exams and orals -----
    assessment_query = (
        db.query(Assessment, SchoolClass, Subject, Teacher)
        .join(SchoolClass, Assessment.class_id == SchoolClass.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .outerjoin(Teacher, Assessment.teacher_id == Teacher.id)
    )

    if role == "admin":
        assessment_query = assessment_query.filter(
            Assessment.establishment_id == payload.get("establishment_id"),
            SchoolClass.establishment_id == payload.get("establishment_id"),
            Subject.establishment_id == payload.get("establishment_id")
        )

    elif role == "teacher":
        assessment_query = (
            assessment_query.join(
                Schedule,
                (Schedule.class_id == Assessment.class_id)
                & (Schedule.subject_id == Assessment.subject_id)
            )
            .filter(
                Schedule.teacher_id == current_teacher.id,
                Assessment.establishment_id == current_teacher.establishment_id,
                SchoolClass.establishment_id == current_teacher.establishment_id,
                Subject.establishment_id == current_teacher.establishment_id
            )
            .distinct()
        )

    elif role in ["student", "parent"]:
        assessment_query = assessment_query.filter(
            Assessment.class_id.in_(visible_class_ids),
            Assessment.establishment_id == payload.get("establishment_id"),
            SchoolClass.establishment_id == payload.get("establishment_id"),
            Subject.establishment_id == payload.get("establishment_id")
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
                f"{teacher.first_name} {teacher.last_name}" if teacher else None
            )
        })

    # Dated events are returned chronologically; weekly schedules remain
    # available through their day_of_week and start_time fields.
    events.sort(key=lambda event: event["event_date"] or "")

    return {"events": events}
