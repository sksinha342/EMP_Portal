from datetime import datetime
from werkzeug.security import check_password_hash, generate_password_hash
from app import db
from flask_login import UserMixin

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    # Roles: 'Admin', 'Examiner', 'Student'
    role = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    # Relationships
    examiner_profile = db.relationship(
        "ExaminerProfile", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    slots = db.relationship("ExaminationSlot", backref="examiner", lazy=True)
    bookings = db.relationship("Booking", backref="student", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    contact_details = db.Column(db.String(120), nullable=True)
    department = db.Column(db.String(120), nullable=False)
    # Status: 'Pending', 'Approved', 'Deactivated'
    status = db.Column(db.String(30), default="Pending", nullable=False)


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(30), unique=True, nullable=False)
    course_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    # Status: 'Active', 'Inactive'
    status = db.Column(db.String(20), default="Active", nullable=False)

    # Relationship: Course <-> Examination
    examinations = db.relationship(
        "Examination", backref="course", lazy=True, cascade="all, delete-orphan"
    )


class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    exam_name = db.Column(db.String(150), nullable=False)
    # Type: 'Viva', 'Practical', 'Project Demo', 'Assessment'
    exam_type = db.Column(db.String(50), default="Viva", nullable=False)
    duration_minutes = db.Column(db.Integer, default=60, nullable=False)
    maximum_marks = db.Column(db.Integer, default=100, nullable=False)

    # Timelines
    slot_creation_start = db.Column(db.DateTime, nullable=True)
    slot_creation_end = db.Column(db.DateTime, nullable=True)
    slot_booking_start = db.Column(db.DateTime, nullable=True)
    slot_booking_end = db.Column(db.DateTime, nullable=True)

    # Manual override flags for Admin to open/close windows anytime
    slot_creation_open = db.Column(db.Boolean, default=False, nullable=False)
    booking_open = db.Column(db.Boolean, default=False, nullable=False)

    # Status: 'Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed'
    status = db.Column(db.String(30), default="Draft", nullable=False)

    # Relationships: Examination <-> Rubric & Examination <-> Slot
    rubrics = db.relationship(
        "ExaminationRubric", backref="examination", lazy=True, cascade="all, delete-orphan"
    )
    slots = db.relationship(
        "ExaminationSlot", backref="examination", lazy=True, cascade="all, delete-orphan"
    )


class ExaminationRubric(db.Model):
    __tablename__ = "examination_rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    criterion_name = db.Column(db.String(150), nullable=False)
    maximum_marks = db.Column(db.Integer, nullable=False)
    weightage = db.Column(db.Float, default=100.0, nullable=False)
    description = db.Column(db.Text, nullable=True)


class ExaminationSlot(db.Model):
    __tablename__ = "examination_slots"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    max_capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    # Status: 'Available', 'Full', 'Cancelled', 'Completed'
    status = db.Column(db.String(20), default="Available", nullable=False)

    # Relationship: Examination Slot <-> Booking
    bookings = db.relationship(
        "Booking", backref="slot", lazy=True, cascade="all, delete-orphan"
    )


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("examination_slots.id"), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.now, nullable=False)
    # Status: 'Booked', 'Cancelled', 'Completed'
    status = db.Column(db.String(20), default="Booked", nullable=False)

    evaluation = db.relationship(
        "Evaluation", backref="booking", uselist=False, cascade="all, delete-orphan"
    )


class Evaluation(db.Model):
    __tablename__ = "evaluations"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), unique=True, nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    marks_obtained = db.Column(db.Float, nullable=False)
    remarks = db.Column(db.Text, nullable=True)
    evaluated_at = db.Column(db.DateTime, default=datetime.now, nullable=False)