
from sqlalchemy import (
    Column, Integer, String, Boolean,
    ForeignKey, Date, DateTime, Numeric, Text
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Establishment(Base):
    __tablename__ = "establishments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    address = Column(String(255))
    email = Column(String(150), unique=True)
    phone = Column(String(30))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    full_name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False)
    is_active = Column(Boolean, default=True)

    parent_id = Column(
        Integer,
        ForeignKey("parents.id"),
        nullable=True,
        unique=True
    )

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=True,
        unique=True
    )

    teacher_id = Column(
        Integer,
        ForeignKey("teachers.id"),
        nullable=True,
        unique=True
    )


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    birth_date = Column(Date)
    gender = Column(String(20))
    class_id = Column(Integer, ForeignKey("classes.id"))

    parents = relationship(
        "Parent",
        secondary="parent_students",
        back_populates="students"
    )


class Teacher(Base):
    __tablename__ = "teachers"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(150))


class Parent(Base):
    __tablename__ = "parents"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    full_name = Column(String(150), nullable=False)
    phone = Column(String(30))
    email = Column(String(150))

    students = relationship(
        "Student",
        secondary="parent_students",
        back_populates="parents"
    )


class ParentStudent(Base):
    __tablename__ = "parent_students"

    parent_id = Column(
        Integer,
        ForeignKey("parents.id"),
        primary_key=True
    )

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        primary_key=True
    )


class SchoolClass(Base):
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    name = Column(String(100), nullable=False)
    academic_year = Column(String(20))


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    name = Column(String(100), nullable=False)


class Grade(Base):
    __tablename__ = "grades"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("teachers.id"))
    score = Column(Numeric(5, 2), nullable=False)
    exam_date = Column(Date)


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    attendance_date = Column(Date, nullable=False)
    status = Column(String(20), nullable=False)
    justification = Column(Text)


class Fee(Base):
    __tablename__ = "fees"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    name = Column(String(100), nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    fee_id = Column(Integer, ForeignKey("fees.id"), nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_date = Column(Date, nullable=False)
    status = Column(String(30), default="paid")


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("teachers.id"))
    day_of_week = Column(String(20))
    start_time = Column(String(10))
    end_time = Column(String(10))


class Homework(Base):
    __tablename__ = "homeworks"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    class_id = Column(
        Integer,
        ForeignKey("classes.id"),
        nullable=False
    )
    subject_id = Column(
        Integer,
        ForeignKey("subjects.id"),
        nullable=False
    )
    teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=True)

    title = Column(String(150), nullable=False)
    instructions = Column(Text, nullable=False)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())
    deadline = Column(DateTime(timezone=True), nullable=False)


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True, index=True)
    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=False
    )
    class_id = Column(
        Integer,
        ForeignKey("classes.id"),
        nullable=False
    )
    subject_id = Column(
        Integer,
        ForeignKey("subjects.id"),
        nullable=False
    )
    teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=True)
    title = Column(String(150), nullable=False)
    assessment_type = Column(String(30), nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer)
    description = Column(Text)


class RegistrationRequest(Base):
    __tablename__ = "registration_requests"

    id = Column(Integer, primary_key=True, index=True)

    establishment_name = Column(String(150), nullable=False)
    responsible_full_name = Column(String(150), nullable=False)
    email = Column(String(150), nullable=False, index=True)
    phone = Column(String(30), nullable=False)
    address = Column(String(255))
    notes = Column(Text)

    status = Column(String(20), nullable=False, default="pending")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    reviewed_at = Column(DateTime(timezone=True))

    reviewed_by_user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    rejection_reason = Column(Text)

    establishment_id = Column(
        Integer,
        ForeignKey("establishments.id"),
        nullable=True
    )


class PasswordSetupToken(Base):
    __tablename__ = "password_setup_tokens"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    # Store the token hash, never the original token
    token_hash = Column(String(255), nullable=False, unique=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    expires_at = Column(DateTime(timezone=True), nullable=False)

    used_at = Column(DateTime(timezone=True), nullable=True)
