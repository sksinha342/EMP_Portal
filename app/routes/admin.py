from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from app import db
from app.models import (
    Booking,
    Course,
    Examination,
    ExaminationRubric,
    ExaminationSlot,
    ExaminerProfile,
    User,
)
from app.routes import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def parse_dt(dt_str):
    if not dt_str:
        return None
    return datetime.strptime(dt_str, "%Y-%m-%dT%H:%M")


@admin_bp.route("/dashboard")
@login_required
@role_required("Admin")
def dashboard():
    q = request.args.get("q", "").strip()

    stats = {
        "courses": Course.query.count(),
        "examinations": Examination.query.count(),
        "examiners": User.query.filter_by(role="Examiner").count(),
        "students": User.query.filter_by(role="Student").count(),
        "slots": ExaminationSlot.query.count(),
        "bookings": Booking.query.count(),
    }

    search_results = None
    if q:
        id_filter = int(q) if q.isdigit() else -1
        search_results = {
            "students": User.query.filter(
                User.role == "Student",
                (User.name.ilike(f"%{q}%")) | (User.id == id_filter),
            ).all(),
            "examiners": User.query.filter(
                User.role == "Examiner",
                (User.name.ilike(f"%{q}%")) | (User.id == id_filter),
            ).all(),
            "examinations": Examination.query.filter(
                (Examination.exam_name.ilike(f"%{q}%")) | (Examination.id == id_filter)
            ).all(),
            "bookings": Booking.query.filter(Booking.id == id_filter).all()
            if q.isdigit()
            else Booking.query.join(User, Booking.student_id == User.id)
            .filter(User.name.ilike(f"%{q}%"))
            .all(),
        }

    recent_bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(10).all()
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        q=q,
        search_results=search_results,
        recent_bookings=recent_bookings,
    )


# ---------------- COURSES CRUD ----------------
@admin_bp.route("/courses", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def courses():
    if request.method == "POST":
        code = request.form.get("course_code", "").strip().upper()
        name = request.form.get("course_name", "").strip()
        desc = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")

        if Course.query.filter_by(course_code=code).first():
            flash("Course code already exists.", "danger")
        else:
            course = Course(
                course_code=code, course_name=name, description=desc, status=status
            )
            db.session.add(course)
            db.session.commit()
            flash("Course created successfully.", "success")
        return redirect(url_for("admin.courses"))

    all_courses = Course.query.order_by(Course.id.desc()).all()
    return render_template("admin/courses.html", courses=all_courses)


@admin_bp.route("/courses/<int:course_id>/edit", methods=["POST"])
@login_required
@role_required("Admin")
def edit_course(course_id):
    course = Course.query.get_or_404(course_id)
    course.course_code = request.form.get("course_code", course.course_code).strip().upper()
    course.course_name = request.form.get("course_name", course.course_name).strip()
    course.description = request.form.get("description", "").strip()
    course.status = request.form.get("status", course.status)
    db.session.commit()
    flash("Course updated.", "success")
    return redirect(url_for("admin.courses"))


@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    db.session.commit()
    flash("Course removed.", "info")
    return redirect(url_for("admin.courses"))


# ---------------- EXAMINATIONS & TIMELINES ----------------
@admin_bp.route("/examinations", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def examinations():
    if request.method == "POST":
        exam = Examination(
            course_id=int(request.form["course_id"]),
            exam_name=request.form["exam_name"].strip(),
            exam_type=request.form.get("exam_type", "Viva"),
            duration_minutes=int(request.form.get("duration_minutes", 60)),
            maximum_marks=int(request.form.get("maximum_marks", 100)),
            slot_creation_start=parse_dt(request.form.get("slot_creation_start")),
            slot_creation_end=parse_dt(request.form.get("slot_creation_end")),
            slot_booking_start=parse_dt(request.form.get("slot_booking_start")),
            slot_booking_end=parse_dt(request.form.get("slot_booking_end")),
            status=request.form.get("status", "Draft"),
        )
        db.session.add(exam)
        db.session.commit()
        flash("Examination created.", "success")
        return redirect(url_for("admin.examinations"))

    all_exams = Examination.query.order_by(Examination.id.desc()).all()
    all_courses = Course.query.filter_by(status="Active").all()
    return render_template("admin/exams.html", exams=all_exams, courses=all_courses)


@admin_bp.route("/examinations/<int:exam_id>/edit", methods=["POST"])
@login_required
@role_required("Admin")
def edit_examination(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    exam.exam_name = request.form.get("exam_name", exam.exam_name).strip()
    exam.exam_type = request.form.get("exam_type", exam.exam_type)
    exam.duration_minutes = int(request.form.get("duration_minutes", exam.duration_minutes))
    exam.maximum_marks = int(request.form.get("maximum_marks", exam.maximum_marks))
    exam.slot_creation_start = parse_dt(request.form.get("slot_creation_start"))
    exam.slot_creation_end = parse_dt(request.form.get("slot_creation_end"))
    exam.slot_booking_start = parse_dt(request.form.get("slot_booking_start"))
    exam.slot_booking_end = parse_dt(request.form.get("slot_booking_end"))
    exam.status = request.form.get("status", exam.status)
    db.session.commit()
    flash("Examination updated.", "success")
    return redirect(url_for("admin.examinations"))


@admin_bp.route("/examinations/<int:exam_id>/toggle/<string:window>", methods=["POST"])
@login_required
@role_required("Admin")
def toggle_exam_window(exam_id, window):
    exam = Examination.query.get_or_404(exam_id)
    if window == "slot_creation":
        exam.slot_creation_open = not exam.slot_creation_open
        if exam.slot_creation_open:
            exam.status = "Slot Creation"
    elif window == "booking":
        exam.booking_open = not exam.booking_open
        if exam.booking_open:
            exam.status = "Booking Open"
        else:
            exam.status = "Closed"
    db.session.commit()
    flash("Examination window updated.", "info")
    return redirect(url_for("admin.examinations"))


@admin_bp.route("/examinations/<int:exam_id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_examination(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash("Examination removed.", "info")
    return redirect(url_for("admin.examinations"))


# ---------------- RUBRICS ----------------
@admin_bp.route("/examinations/<int:exam_id>/rubrics", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def rubrics(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if request.method == "POST":
        rubric = ExaminationRubric(
            examination_id=exam.id,
            criterion_name=request.form["criterion_name"].strip(),
            maximum_marks=int(request.form["maximum_marks"]),
            weightage=float(request.form.get("weightage", 100)),
            description=request.form.get("description", "").strip(),
        )
        db.session.add(rubric)
        db.session.commit()
        flash("Rubric criterion added.", "success")
        return redirect(url_for("admin.rubrics", exam_id=exam.id))

    return render_template("admin/rubrics.html", exam=exam)


@admin_bp.route("/rubrics/<int:rubric_id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_rubric(rubric_id):
    rubric = ExaminationRubric.query.get_or_404(rubric_id)
    exam_id = rubric.examination_id
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric removed.", "info")
    return redirect(url_for("admin.rubrics", exam_id=exam_id))


# ---------------- EXAMINERS (ADD, APPROVE, DEACTIVATE) ----------------
@admin_bp.route("/examiners", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def examiners():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        department = request.form.get("department", "General").strip()
        contact = request.form.get("contact_details", "").strip()

        if User.query.filter_by(email=email).first():
            flash("Email already exists.", "danger")
        else:
            user = User(name=name, email=email, role="Examiner", is_active=True)
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            profile = ExaminerProfile(
                user_id=user.id,
                department=department,
                contact_details=contact,
                status="Approved",
            )
            db.session.add(profile)
            db.session.commit()
            flash("Examiner added and approved.", "success")
        return redirect(url_for("admin.examiners"))

    all_examiners = User.query.filter_by(role="Examiner").all()
    all_students = User.query.filter_by(role="Student").all()
    return render_template(
        "admin/examiners.html", examiners=all_examiners, students=all_students
    )


@admin_bp.route("/examiners/<int:user_id>/status/<string:action>", methods=["POST"])
@login_required
@role_required("Admin")
def update_examiner_status(user_id, action):
    user = User.query.get_or_404(user_id)
    if user.examiner_profile:
        if action == "approve":
            user.examiner_profile.status = "Approved"
            user.is_active = True
            flash(f"{user.name} approved.", "success")
        elif action == "deactivate":
            user.examiner_profile.status = "Deactivated"
            user.is_active = False
            flash(f"{user.name} deactivated.", "warning")
        db.session.commit()
    return redirect(url_for("admin.examiners"))


# ---------------- SLOTS, BOOKINGS, RESCHEDULE & REASSIGN EXAMINER ----------------
@admin_bp.route("/slots-bookings")
@login_required
@role_required("Admin")
def slots_bookings():
    slots = ExaminationSlot.query.order_by(ExaminationSlot.slot_date.desc()).all()
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    approved_examiners = (
        User.query.join(ExaminerProfile)
        .filter(User.role == "Examiner", ExaminerProfile.status == "Approved")
        .all()
    )
    return render_template(
        "admin/slots_bookings.html",
        slots=slots,
        bookings=bookings,
        approved_examiners=approved_examiners,
    )


@admin_bp.route("/slots/<int:slot_id>/reassign", methods=["POST"])
@login_required
@role_required("Admin")
def reassign_examiner(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    new_examiner_id = int(request.form["examiner_id"])
    slot.examiner_id = new_examiner_id
    db.session.commit()
    flash("Assigned examiner updated for slot.", "success")
    return redirect(url_for("admin.slots_bookings"))


@admin_bp.route("/bookings/<int:booking_id>/reschedule", methods=["POST"])
@login_required
@role_required("Admin")
def reschedule_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    new_slot_id = int(request.form["new_slot_id"])
    new_slot = ExaminationSlot.query.get_or_404(new_slot_id)
    old_slot = booking.slot

    if new_slot.available_seats <= 0:
        flash("Target slot is full.", "danger")
        return redirect(url_for("admin.slots_bookings"))

    # Free seat in old slot
    old_slot.available_seats += 1
    if old_slot.available_seats > 0 and old_slot.status == "Full":
        old_slot.status = "Available"

    # Occupy seat in new slot
    booking.slot_id = new_slot.id
    booking.status = "Booked"
    new_slot.available_seats -= 1
    if new_slot.available_seats == 0:
        new_slot.status = "Full"

    db.session.commit()
    flash("Booking rescheduled successfully.", "success")
    return redirect(url_for("admin.slots_bookings"))