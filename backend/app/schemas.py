
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
    field_validator,
    model_validator,
)
from datetime import date, datetime


# =========================
# COMMON VALIDATORS
# =========================

def clean_required_text(value: str) -> str:
    value = value.strip()

    if not value:
        raise ValueError("This field cannot be empty.")

    return value


def clean_optional_text(value):
    if value is None:
        return None

    value = value.strip()
    return value or None


def validate_password_length(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError(
            "Password must not exceed 72 UTF-8 bytes."
        )

    return value


# =========================
# ESTABLISHMENT SCHEMAS
# =========================

class EstablishmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    address: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        return clean_required_text(value)

    @field_validator("address", "phone")
    @classmethod
    def clean_optional_fields(cls, value):
        return clean_optional_text(value)


class EstablishmentUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    address: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        return clean_required_text(value)

    @field_validator("address", "phone")
    @classmethod
    def clean_optional_fields(cls, value):
        return clean_optional_text(value)


class EstablishmentResponse(BaseModel):
    id: int
    name: str
    address: str | None = None
    email: str | None = None
    phone: str | None = None

    model_config = ConfigDict(from_attributes=True)


# =========================
# USER SCHEMAS
# =========================

class UserCreate(BaseModel):
    establishment_id: int = Field(gt=0)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: str = Field(min_length=1, max_length=30)

    parent_id: int | None = Field(default=None, gt=0)
    student_id: int | None = Field(default=None, gt=0)
    teacher_id: int | None = Field(default=None, gt=0)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value):
        return clean_required_text(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        return validate_password_length(value)

    @field_validator("role")
    @classmethod
    def validate_role_text(cls, value):
        return clean_required_text(value)


class UserUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    role: str = Field(min_length=1, max_length=30)
    is_active: bool

    parent_id: int | None = Field(default=None, gt=0)
    student_id: int | None = Field(default=None, gt=0)
    teacher_id: int | None = Field(default=None, gt=0)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value):
        return clean_required_text(value)

    @field_validator("role")
    @classmethod
    def validate_role_text(cls, value):
        return clean_required_text(value)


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


# =========================
# STUDENT SCHEMAS
# =========================

class StudentCreate(BaseModel):
    establishment_id: int = Field(gt=0)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)

    birth_date: date | None = None
    gender: str | None = Field(default=None, max_length=20)
    class_id: int | None = Field(default=None, gt=0)

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_names(cls, value):
        return clean_required_text(value)

    @field_validator("gender")
    @classmethod
    def clean_gender(cls, value):
        return clean_optional_text(value)


class StudentResponse(BaseModel):
    id: int
    establishment_id: int
    first_name: str
    last_name: str
    birth_date: date | None = None
    gender: str | None = None
    class_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


# =========================
# TEACHER SCHEMAS
# =========================

class TeacherCreate(BaseModel):
    establishment_id: int = Field(gt=0)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr | None = None

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_names(cls, value):
        return clean_required_text(value)


class TeacherResponse(BaseModel):
    id: int
    establishment_id: int
    first_name: str
    last_name: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)


# =========================
# CLASS SCHEMAS
# =========================

class SchoolClassCreate(BaseModel):
    establishment_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    academic_year: str | None = Field(default=None, max_length=20)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        return clean_required_text(value)

    @field_validator("academic_year")
    @classmethod
    def clean_academic_year(cls, value):
        return clean_optional_text(value)


class SchoolClassResponse(BaseModel):
    id: int
    establishment_id: int
    name: str
    academic_year: str | None = None

    model_config = ConfigDict(from_attributes=True)


# =========================
# SUBJECT SCHEMAS
# =========================

class SubjectCreate(BaseModel):
    establishment_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        return clean_required_text(value)


class SubjectResponse(BaseModel):
    id: int
    establishment_id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


# =========================
# PARENT SCHEMAS
# =========================

class ParentCreate(BaseModel):
    establishment_id: int = Field(gt=0)
    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value):
        return clean_required_text(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value):
        return clean_optional_text(value)


class ParentResponse(BaseModel):
    id: int
    establishment_id: int
    full_name: str
    phone: str | None = None
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ParentStudentCreate(BaseModel):
    parent_id: int = Field(gt=0)
    student_id: int = Field(gt=0)


class ParentStudentResponse(BaseModel):
    parent_id: int
    student_id: int

    model_config = ConfigDict(from_attributes=True)


# =========================
# GRADE SCHEMAS
# =========================

class GradeCreate(BaseModel):
    student_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    teacher_id: int | None = Field(default=None, gt=0)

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
    student_id: int = Field(gt=0)
    attendance_date: date
    status: str = Field(min_length=1, max_length=20)
    justification: str | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        return clean_required_text(value)

    @field_validator("justification")
    @classmethod
    def clean_justification(cls, value):
        return clean_optional_text(value)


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
    class_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    teacher_id: int | None = Field(default=None, gt=0)

    day_of_week: str | None = Field(default=None, max_length=20)
    start_time: str | None = Field(default=None, max_length=10)
    end_time: str | None = Field(default=None, max_length=10)

    @field_validator("day_of_week", "start_time", "end_time")
    @classmethod
    def clean_schedule_fields(cls, value):
        return clean_optional_text(value)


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
    establishment_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        return clean_required_text(value)


class FeeResponse(BaseModel):
    id: int
    establishment_id: int
    name: str
    amount: float

    model_config = ConfigDict(from_attributes=True)


# =========================
# PAYMENT SCHEMAS
# =========================

class PaymentCreate(BaseModel):
    student_id: int = Field(gt=0)
    fee_id: int = Field(gt=0)
    amount: float = Field(gt=0)
    payment_date: date
    status: str = Field(default="paid", min_length=1, max_length=30)

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        return clean_required_text(value)


class PaymentResponse(BaseModel):
    id: int
    student_id: int
    fee_id: int
    amount: float
    payment_date: date
    status: str

    model_config = ConfigDict(from_attributes=True)


# =========================
# AUTHENTICATION SCHEMAS
# =========================

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


# =========================
# HOMEWORK SCHEMAS
# =========================

class HomeworkCreate(BaseModel):
    class_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)

    title: str = Field(min_length=1, max_length=150)
    instructions: str = Field(min_length=1)
    deadline: datetime

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        return clean_required_text(value)

    @field_validator("instructions")
    @classmethod
    def validate_instructions(cls, value):
        return clean_required_text(value)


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
    class_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)

    title: str = Field(min_length=1, max_length=150)
    assessment_type: str = Field(min_length=1, max_length=30)

    scheduled_at: datetime
    duration_minutes: int | None = Field(default=None, gt=0)
    description: str | None = None

    @field_validator("title", "assessment_type")
    @classmethod
    def validate_required_fields(cls, value):
        return clean_required_text(value)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value):
        return clean_optional_text(value)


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

    @field_validator(
        "establishment_name",
        "responsible_full_name",
        "phone"
    )
    @classmethod
    def validate_required_text(cls, value):
        return clean_required_text(value)

    @field_validator("address", "notes")
    @classmethod
    def clean_optional_fields(cls, value):
        return clean_optional_text(value)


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
        return clean_optional_text(value)


# =========================
# PASSWORD SETUP SCHEMAS
# =========================

class PasswordSetupRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)

    new_password: str = Field(min_length=8, max_length=72)
    confirm_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password", "confirm_password")
    @classmethod
    def validate_passwords(cls, value):
        return validate_password_length(value)

    @model_validator(mode="after")
    def validate_password_confirmation(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")

        return self
