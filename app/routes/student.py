from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from app import db
from app.models import Booking, Course, Examination, ExaminationSlot
from app.routes import role_required

student_bp = Blueprint("student", __name__, url_prefix="/student")


def is_booking_allowed(exam):
    now = datetime.now()
    if exam.booking_open:
        return True
    if exam.slot_booking_start and exam.slot_booking_end:
        return exam.slot_booking_start <= now <= exam.slot_booking_end
    return False


def can_cancel_booking(booking):
    exam = booking.slot.examination
    if booking.status != "Booked":
        return False
    if exam.slot_booking_end and datetime.now() > exam.slot_booking_end:
        return False
    return True


@student_bp.route("/dashboard")
@login_required
@role_required("Student")
def dashboard():
    now = datetime.now()
    my_bookings = (
        Booking.query.filter_by(student_id=current_user.id)
        .order_by(Booking.booking_date.desc())
        .all()
    )

    upcoming_bookings = [
        b
        for b in my_bookings
        if b.status == "Booked"
        and datetime.combine(b.slot.slot_date, b.slot.start_time) >= now
    ]
    completed_bookings = [
        b for b in my_bookings if b.status == "Completed" or b.evaluation is not None
    ]

    stats = {
        "total_bookings": len(my_bookings),
        "upcoming_exams": len(upcoming_bookings),
        "completed_exams": len(completed_bookings),
    }

    return render_template(
        "student/dashboard.html",
        stats=stats,
        upcoming_bookings=upcoming_bookings,
        recent_bookings=my_bookings[:5],
    )


@student_bp.route("/profile", methods=["GET", "POST"])
@login_required
@role_required("Student")
def profile():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not name or not email:
            flash("Name and email are required.", "danger")
            return redirect(url_for("student.profile"))

        existing = Booking.query.filter_by()
        from app.models import User

        taken = User.query.filter(User.email == email, User.id != current_user.id).first()
        if taken:
            flash("Email already used by another account.", "danger")
            return redirect(url_for("student.profile"))

        current_user.name = name
        current_user.email = email
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("student.profile"))

    return render_template("student/profile.html")


@student_bp.route("/examinations")
@login_required
@role_required("Student")
def examinations():
    q = request.args.get("q", "").strip()
    exam_type = request.args.get("exam_type", "").strip()
    course_id = request.args.get("course_id", "").strip()

    query = Examination.query.join(Course)
    if q:
        query = query.filter(
            (Examination.exam_name.ilike(f"%{q}%"))
            | (Course.course_name.ilike(f"%{q}%"))
            | (Course.course_code.ilike(f"%{q}%"))
        )
    if exam_type:
        query = query.filter(Examination.exam_type == exam_type)
    if course_id.isdigit():
        query = query.filter(Examination.course_id == int(course_id))

    exams = query.order_by(Examination.id.desc()).all()
    courses = Course.query.order_by(Course.course_code).all()

    my_active_exam_ids = {
        b.slot.examination_id
        for b in Booking.query.filter_by(student_id=current_user.id).all()
        if b.status in ("Booked", "Completed")
    }
    booking_open_map = {e.id: is_booking_allowed(e) for e in exams}

    return render_template(
        "student/exams.html",
        exams=exams,
        courses=courses,
        q=q,
        exam_type=exam_type,
        course_id=course_id,
        my_active_exam_ids=my_active_exam_ids,
        booking_open_map=booking_open_map,
    )


@student_bp.route("/examinations/<int:exam_id>/slots")
@login_required
@role_required("Student")
def view_slots(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    slots = (
        ExaminationSlot.query.filter_by(examination_id=exam.id)
        .order_by(ExaminationSlot.slot_date, ExaminationSlot.start_time)
        .all()
    )

    existing_booking = Booking.query.filter(
        Booking.student_id == current_user.id,
        Booking.status.in_(["Booked", "Completed"]),
        Booking.slot.has(examination_id=exam.id),
    ).first()

    return render_template(
        "student/slots.html",
        exam=exam,
        slots=slots,
        booking_open=is_booking_allowed(exam),
        existing_booking=existing_booking,
    )


@student_bp.route("/slots/<int:slot_id>/book", methods=["POST"])
@login_required
@role_required("Student")
def book_slot(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    exam = slot.examination

    if not is_booking_allowed(exam):
        flash("Student slot booking is closed for this examination.", "danger")
        return redirect(url_for("student.view_slots", exam_id=exam.id))

    if slot.status != "Available" or slot.available_seats <= 0:
        flash("This examination slot is full or unavailable.", "danger")
        return redirect(url_for("student.view_slots", exam_id=exam.id))

    duplicate = Booking.query.filter(
        Booking.student_id == current_user.id,
        Booking.status.in_(["Booked", "Completed"]),
        Booking.slot.has(examination_id=exam.id),
    ).first()
    if duplicate:
        flash("You already have an active booking for this examination.", "warning")
        return redirect(url_for("student.view_slots", exam_id=exam.id))

    booking = Booking(
        student_id=current_user.id,
        slot_id=slot.id,
        status="Booked",
    )
    db.session.add(booking)

    slot.available_seats -= 1
    if slot.available_seats <= 0:
        slot.available_seats = 0
        slot.status = "Full"

    db.session.commit()
    flash("Slot booked successfully!", "success")
    return redirect(url_for("student.history"))


@student_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
@role_required("Student")
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.student_id != current_user.id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for("student.history"))

    if not can_cancel_booking(booking):
        flash("Booking cannot be cancelled after deadline or if already completed.", "danger")
        return redirect(url_for("student.history"))

    slot = booking.slot
    booking.status = "Cancelled"

    if slot.available_seats < slot.max_capacity:
        slot.available_seats += 1
    if slot.status == "Full" and slot.available_seats > 0:
        slot.status = "Available"

    db.session.commit()
    flash("Booking cancelled and seat released.", "info")
    return redirect(url_for("student.history"))


@student_bp.route("/history")
@login_required
@role_required("Student")
def history():
    bookings = (
        Booking.query.filter_by(student_id=current_user.id)
        .order_by(Booking.booking_date.desc())
        .all()
    )
    cancel_allowed_map = {b.id: can_cancel_booking(b) for b in bookings}
    return render_template(
        "student/history.html",
        bookings=bookings,
        cancel_allowed_map=cancel_allowed_map,
    )