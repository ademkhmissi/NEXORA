from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
    field_validator,
    model_validator
)
from datetime import date, datetime


class EstablishmentCreate(BaseModel):
    name: str
    address: str | None = None
    email: str | None = None
    phone: str | None = None


class EstablishmentResponse(BaseModel):
    id: int
    name: str
    address: str | None = None
    email: str | None = None
    phone: str | None = None

    model_config = ConfigDict(from_attributes=True)
class EstablishmentUpdate(BaseModel):
    name: str
    address: str | None = None
    email: str | None = None
    phone: str | None = None
# =========================
# USER SCHEMAS
# =========================

class UserCreate(BaseModel):
    establishment_id: int
    full_name: str
    email: str
    password: str
    role: str
    parent_id: int | None = None
    student_id: int | None = None
    teacher_id: int | None = None


class UserResponse(BaseModel):
    id: int
    establishment_id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    parent_id: int | None = None
    student_id: int | None = None
    teacher_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    full_name: str
    email: str
    role: str
    is_active: bool
    parent_id: int | None = None
    student_id: int | None = None
    teacher_id: int | None = None

class StudentCreate(BaseModel):
    establishment_id: int
    first_name: str
    last_name: str
    birth_date: date | None = None
    gender: str | None = None
    class_id: int | None = None


class StudentResponse(BaseModel):
    id: int
    establishment_id: int
    first_name: str
    last_name: str
    birth_date: date | None = None
    gender: str | None = None
    class_id: int | None = None

    model_config = ConfigDict(from_attributes=True)

class TeacherCreate(BaseModel):
    establishment_id: int
    first_name: str
    last_name: str
    email: str | None = None


class TeacherResponse(BaseModel):
    id: int
    establishment_id: int
    first_name: str
    last_name: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)

class SchoolClassCreate(BaseModel):
    establishment_id: int
    name: str
    academic_year: str | None = None


class SchoolClassResponse(BaseModel):
    id: int
    establishment_id: int
    name: str
    academic_year: str | None = None

    model_config = ConfigDict(from_attributes=True)
class SubjectCreate(BaseModel):
    establishment_id: int
    name: str


class SubjectResponse(BaseModel):
    id: int
    establishment_id: int
    name: str

    model_config = ConfigDict(from_attributes=True)

class ParentCreate(BaseModel):
    establishment_id: int
    full_name: str
    phone: str | None = None
    email: str | None = None


class ParentResponse(BaseModel):
    id: int
    establishment_id: int
    full_name: str
    phone: str | None = None
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ParentStudentCreate(BaseModel):
    parent_id: int
    student_id: int


class ParentStudentResponse(BaseModel):
    parent_id: int
    student_id: int

    model_config = ConfigDict(from_attributes=True)

    
class GradeCreate(BaseModel):
    student_id: int
    subject_id: int
    teacher_id: int | None = None
    score: float = Field(ge=0, le=20)
    exam_date: date | None = None

    @field_validator("score")
    @classmethod
    def validate_score(cls, value):
        if abs(value * 4 - round(value * 4)) > 0.000001:
            raise ValueError(
                "Score must be a multiple of 0.25."
            )
        return value

class GradeResponse(BaseModel):
    id: int
    student_id: int
    subject_id: int
    teacher_id: int | None = None
    score: float
    exam_date: date | None = None

    model_config = ConfigDict(from_attributes=True)
# =========================
# ATTENDANCE SCHEMAS
# =========================

class AttendanceCreate(BaseModel):
    student_id: int
    attendance_date: date
    status: str
    justification: str | None = None


class AttendanceResponse(BaseModel):
    id: int
    student_id: int
    attendance_date: date
    status: str
    justification: str | None = None

    model_config = ConfigDict(from_attributes=True)

# =========================
# SCHEDULE SCHEMAS
# =========================

class ScheduleCreate(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: int | None = None
    day_of_week: str | None = None
    start_time: str | None = None
    end_time: str | None = None


class ScheduleResponse(BaseModel):
    id: int
    class_id: int
    subject_id: int
    teacher_id: int | None = None
    day_of_week: str | None = None
    start_time: str | None = None
    end_time: str | None = None

    model_config = ConfigDict(from_attributes=True)

# =========================
# FEES SCHEMAS
# =========================

class FeeCreate(BaseModel):
    establishment_id: int
    name: str
    amount: float


class FeeResponse(BaseModel):
    id: int
    establishment_id: int
    name: str
    amount: float

    model_config = ConfigDict(from_attributes=True)

# =========================
# PAYMENTS SCHEMAS
# =========================

class PaymentCreate(BaseModel):
    student_id: int
    fee_id: int
    amount: float
    payment_date: date
    status: str = "paid"


class PaymentResponse(BaseModel):
    id: int
    student_id: int
    fee_id: int
    amount: float
    payment_date: date
    status: str

    model_config = ConfigDict(from_attributes=True)

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str

# =========================
# HOMEWORK SCHEMAS
# =========================

class HomeworkCreate(BaseModel):
    class_id: int
    subject_id: int
    title: str
    instructions: str
    deadline: datetime


class HomeworkResponse(BaseModel):
    id: int
    establishment_id: int
    class_id: int
    subject_id: int
    teacher_id: int | None = None
    title: str
    instructions: str
    assigned_at: datetime | None = None
    deadline: datetime

    model_config = ConfigDict(from_attributes=True)


# =========================
# ASSESSMENT SCHEMAS
# =========================

class AssessmentCreate(BaseModel):
    class_id: int
    subject_id: int
    title: str
    assessment_type: str
    scheduled_at: datetime
    duration_minutes: int | None = None
    description: str | None = None


class AssessmentResponse(BaseModel):
    id: int
    establishment_id: int
    class_id: int
    subject_id: int
    teacher_id: int | None = None
    title: str
    assessment_type: str
    scheduled_at: datetime
    duration_minutes: int | None = None
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


# =========================
# REGISTRATION SCHEMAS
# =========================

class RegistrationRequestCreate(BaseModel):
    establishment_name: str = Field(min_length=2, max_length=150)
    responsible_full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=6, max_length=30)
    address: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("establishment_name", "responsible_full_name", "phone")
    @classmethod
    def validate_required_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("address", "notes")
    @classmethod
    def clean_optional_text(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value


class RegistrationRequestResponse(BaseModel):
    id: int
    establishment_name: str
    responsible_full_name: str
    email: str
    phone: str
    address: str | None = None
    notes: str | None = None
    status: str
    created_at: datetime | None = None
    reviewed_at: datetime | None = None
    rejection_reason: str | None = None
    establishment_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class RegistrationReject(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value


# =========================
# PASSWORD SETUP SCHEMAS
# =========================

class PasswordSetupRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=72)
    confirm_password: str = Field(min_length=8, max_length=72)

    @model_validator(mode="after")
    def validate_password_confirmation(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self
