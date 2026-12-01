from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


# =========================
# AUTH & REGISTRATION
# =========================
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Login(LoginRequest):
    pass


class UserLogin(LoginRequest):
    pass


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Token(TokenResponse):
    pass


class SchoolRegistrationCreate(BaseModel):
    establishment_name: str = Field(..., min_length=2, max_length=150)
    responsible_full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(..., min_length=6, max_length=30)
    address: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None


class RegistrationRequestCreate(SchoolRegistrationCreate):
    pass


class SchoolRegistrationOut(BaseModel):
    id: int
    establishment_name: str
    responsible_full_name: str
    email: str
    phone: str
    address: Optional[str] = None
    notes: Optional[str] = None
    status: str
    rejection_reason: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SchoolRegistrationResponse(SchoolRegistrationOut):
    pass


class RegistrationRequestOut(SchoolRegistrationOut):
    pass


class RegistrationRequestResponse(SchoolRegistrationOut):
    pass


class RejectRegistrationRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=1000)


class RegistrationRejectRequest(RejectRegistrationRequest):
    pass


class RejectRegistration(RejectRegistrationRequest):
    pass
class RegistrationReject(RejectRegistrationRequest):
    pass

class SetNewPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=72)
    confirm_password: str = Field(..., min_length=8, max_length=72)


class ActivateAccountRequest(SetNewPasswordRequest):
    pass


class SetPasswordRequest(SetNewPasswordRequest):
    pass

class PasswordSetupRequest(SetNewPasswordRequest):
    pass
# =========================
# ESTABLISHMENTS
# =========================
class EstablishmentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None


class EstablishmentCreate(EstablishmentBase):
    pass


class EstablishmentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None


class EstablishmentOut(EstablishmentBase):
    id: int

    class Config:
        from_attributes = True


class EstablishmentResponse(EstablishmentOut):
    pass


# =========================
# USERS & PARENTS
# =========================
class UserBase(BaseModel):
    establishment_id: Optional[int] = None
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    role: str
    parent_id: Optional[int] = None
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=72)


class UserUpdate(BaseModel):
    establishment_id: Optional[int] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    role: Optional[str] = None
    parent_id: Optional[int] = None
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    establishment_id: Optional[int] = None
    full_name: str
    email: str
    role: str
    parent_id: Optional[int] = None
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None
    is_active: bool

    class Config:
        from_attributes = True


class UserResponse(UserOut):
    pass


class ParentBase(BaseModel):
    establishment_id: int
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[EmailStr] = None


class ParentCreate(ParentBase):
    pass


class ParentUpdate(BaseModel):
    establishment_id: Optional[int] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[EmailStr] = None


class ParentOut(ParentBase):
    id: int

    class Config:
        from_attributes = True


class ParentResponse(ParentOut):
    pass


class ParentStudentCreate(BaseModel):
    parent_id: int
    student_id: int


class ParentStudentOut(ParentStudentCreate):
    id: int

    class Config:
        from_attributes = True


class ParentStudentResponse(ParentStudentOut):
    pass


# =========================
# CLASSES, STUDENTS, TEACHERS, SUBJECTS
# =========================
class ClassBase(BaseModel):
    establishment_id: int
    name: str = Field(..., min_length=1, max_length=100)
    academic_year: Optional[str] = Field(None, max_length=30)


class ClassCreate(ClassBase):
    pass


class SchoolClassCreate(ClassBase):
    pass


class ClassUpdate(BaseModel):
    establishment_id: Optional[int] = None
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    academic_year: Optional[str] = Field(None, max_length=30)


class SchoolClassUpdate(ClassUpdate):
    pass


class ClassOut(ClassBase):
    id: int

    class Config:
        from_attributes = True


class ClassResponse(ClassOut):
    pass


class SchoolClassOut(ClassOut):
    pass


class SchoolClassResponse(ClassOut):
    pass


class StudentBase(BaseModel):
    establishment_id: int
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    birth_date: Optional[date] = None
    gender: Optional[str] = None
    class_id: Optional[int] = None

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, v: Optional[date]) -> Optional[date]:
        if v and (v.year < 1900 or v.year > 2099):
            raise ValueError("Year must be between 1900 and 2099")
        return v


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    establishment_id: Optional[int] = None
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    birth_date: Optional[date] = None
    gender: Optional[str] = None
    class_id: Optional[int] = None


class StudentOut(StudentBase):
    id: int

    class Config:
        from_attributes = True


class StudentResponse(StudentOut):
    pass


class TeacherBase(BaseModel):
    establishment_id: int
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: Optional[EmailStr] = None


class TeacherCreate(TeacherBase):
    pass


class TeacherUpdate(BaseModel):
    establishment_id: Optional[int] = None
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None


class TeacherOut(TeacherBase):
    id: int

    class Config:
        from_attributes = True


class TeacherResponse(TeacherOut):
    pass


class SubjectBase(BaseModel):
    establishment_id: int
    name: str = Field(..., min_length=1, max_length=100)


class SubjectCreate(SubjectBase):
    pass


class SubjectUpdate(BaseModel):
    establishment_id: Optional[int] = None
    name: Optional[str] = Field(None, min_length=1, max_length=100)


class SubjectOut(SubjectBase):
    id: int

    class Config:
        from_attributes = True


class SubjectResponse(SubjectOut):
    pass


# =========================
# GRADES & ATTENDANCE
# =========================
class GradeBase(BaseModel):
    student_id: int
    subject_id: int
    teacher_id: Optional[int] = None
    score: float = Field(..., ge=0, le=20)
    exam_date: Optional[date] = None

    @field_validator("score")
    @classmethod
    def validate_score_quarter(cls, v: float) -> float:
        if abs(v * 4 - round(v * 4)) > 1e-6:
            raise ValueError("Score must be in increments of 0.25")
        return v


class GradeCreate(GradeBase):
    pass


class GradeUpdate(BaseModel):
    student_id: Optional[int] = None
    subject_id: Optional[int] = None
    teacher_id: Optional[int] = None
    score: Optional[float] = Field(None, ge=0, le=20)
    exam_date: Optional[date] = None


class GradeOut(GradeBase):
    id: int

    class Config:
        from_attributes = True


class GradeResponse(GradeOut):
    pass


class AttendanceBase(BaseModel):
    student_id: int
    attendance_date: date
    status: str  # Present, Absent, Late, Excused
    justification: Optional[str] = None


class AttendanceCreate(AttendanceBase):
    pass


class AttendanceUpdate(BaseModel):
    student_id: Optional[int] = None
    attendance_date: Optional[date] = None
    status: Optional[str] = None
    justification: Optional[str] = None


class AttendanceOut(AttendanceBase):
    id: int

    class Config:
        from_attributes = True


class AttendanceResponse(AttendanceOut):
    pass


# =========================
# SCHEDULES, HOMEWORKS, ASSESSMENTS, CALENDAR
# =========================
class ScheduleBase(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: Optional[int] = None
    day_of_week: str
    start_time: str
    end_time: str


class ScheduleCreate(ScheduleBase):
    pass


class ScheduleUpdate(BaseModel):
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    teacher_id: Optional[int] = None
    day_of_week: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None


class ScheduleOut(ScheduleBase):
    id: int

    class Config:
        from_attributes = True


class ScheduleResponse(ScheduleOut):
    pass


class HomeworkBase(BaseModel):
    class_id: int
    subject_id: int
    title: str = Field(..., min_length=1, max_length=200)
    instructions: str
    deadline: datetime


class HomeworkCreate(HomeworkBase):
    pass


class HomeworkUpdate(BaseModel):
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    instructions: Optional[str] = None
    deadline: Optional[datetime] = None


class HomeworkOut(HomeworkBase):
    id: int

    class Config:
        from_attributes = True


class HomeworkResponse(HomeworkOut):
    pass


class AssessmentBase(BaseModel):
    class_id: int
    subject_id: int
    title: str = Field(..., min_length=1, max_length=200)
    assessment_type: str  # control, exam, oral
    scheduled_at: datetime
    duration_minutes: Optional[int] = Field(None, gt=0)
    description: Optional[str] = None


class AssessmentCreate(AssessmentBase):
    pass


class AssessmentUpdate(BaseModel):
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    assessment_type: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(None, gt=0)
    description: Optional[str] = None


class AssessmentOut(AssessmentBase):
    id: int

    class Config:
        from_attributes = True


class AssessmentResponse(AssessmentOut):
    pass


class CalendarEventOut(BaseModel):
    event_id: str
    event_type: str
    title: str
    class_id: Optional[int] = None
    class_name: Optional[str] = None
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    day_of_week: Optional[str] = None
    event_date: Optional[str] = None
    deadline: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_minutes: Optional[int] = None
    assessment_type: Optional[str] = None
    instructions: Optional[str] = None


class CalendarResponse(BaseModel):
    events: List[CalendarEventOut]


# =========================
# FEES & PAYMENTS
# =========================
class FeeBase(BaseModel):
    establishment_id: int
    name: str = Field(..., min_length=1, max_length=150)
    amount: float = Field(..., gt=0)


class FeeCreate(FeeBase):
    pass


class FeeUpdate(BaseModel):
    establishment_id: Optional[int] = None
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    amount: Optional[float] = Field(None, gt=0)


class FeeOut(FeeBase):
    id: int

    class Config:
        from_attributes = True


class FeeResponse(FeeOut):
    pass


class PaymentBase(BaseModel):
    student_id: int
    fee_id: int
    amount: float = Field(..., gt=0)
    payment_date: date
    status: str = "paid"


class PaymentCreate(PaymentBase):
    pass


class PaymentUpdate(BaseModel):
    student_id: Optional[int] = None
    fee_id: Optional[int] = None
    amount: Optional[float] = Field(None, gt=0)
    payment_date: Optional[date] = None
    status: Optional[str] = None


class PaymentOut(PaymentBase):
    id: int

    class Config:
        from_attributes = True


class PaymentResponse(PaymentOut):
    pass