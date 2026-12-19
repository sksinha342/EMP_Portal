from datetime import datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from app import db
from app.models import (
    Booking,
    Evaluation,
    Examination,
    ExaminationSlot,
    ExaminerProfile,
)
from app.routes import role_required

examiner_bp = Blueprint("examiner", __name__, url_prefix="/examiner")


def is_slot_creation_allowed(exam):
    now = datetime.now()
    if exam.slot_creation_open:
        return True
    if exam.slot_creation_start and exam.slot_creation_end:
        return exam.slot_creation_start <= now <= exam.slot_creation_end
    return False


def has_any_booking(slot):
    return any(b.status != "Cancelled" for b in slot.bookings)


@examiner_bp.route("/dashboard")
@login_required
@role_required("Examiner")
def dashboard():
    profile = current_user.examiner_profile
    if not profile or profile.status != "Approved" or not current_user.is_active:
        flash("Access denied. Examiner profile is not approved.", "danger")
        return redirect(url_for("auth.logout"))

    my_slots = (
        ExaminationSlot.query.filter_by(examiner_id=current_user.id)
        .order_by(ExaminationSlot.slot_date.desc())
        .all()
    )

    assigned_exam_ids = {s.examination_id for s in my_slots}
    assigned_exams = (
        Examination.query.filter(Examination.id.in_(assigned_exam_ids)).all()
        if assigned_exam_ids
        else []
    )
    open_creation_exams = [
        e for e in Examination.query.all() if is_slot_creation_allowed(e)
    ]

    total_booked_students = 0
    pending_evaluations = 0
    for s in my_slots:
        active_bookings = [b for b in s.bookings if b.status != "Cancelled"]
        total_booked_students += len(active_bookings)
        for b in active_bookings:
            if not b.evaluation:
                pending_evaluations += 1

    stats = {
        "assigned_exams": len(assigned_exams),
        "created_slots": len(my_slots),
        "booked_students": total_booked_students,
        "pending_evaluations": pending_evaluations,
    }

    return render_template(
        "examiner/dashboard.html",
        stats=stats,
        assigned_exams=assigned_exams,
        open_creation_exams=open_creation_exams,
        slots=my_slots,
    )


@examiner_bp.route("/profile", methods=["GET", "POST"])
@login_required
@role_required("Examiner")
def profile():
    ex_profile = current_user.examiner_profile
    if not ex_profile:
        ex_profile = ExaminerProfile(user_id=current_user.id, department="General")
        db.session.add(ex_profile)
        db.session.commit()

    if request.method == "POST":
        current_user.name = request.form.get("name", current_user.name).strip()
        ex_profile.department = request.form.get("department", ex_profile.department).strip()
        ex_profile.contact_details = request.form.get("contact_details", "").strip()
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("examiner.profile"))

    return render_template("examiner/profile.html", profile=ex_profile)


@examiner_bp.route("/slots", methods=["GET", "POST"])
@login_required
@role_required("Examiner")
def slots():
    if not current_user.examiner_profile or current_user.examiner_profile.status != "Approved":
        flash("Only approved examiners can manage slots.", "warning")
        return redirect(url_for("examiner.dashboard"))

    all_exams = Examination.query.order_by(Examination.id.desc()).all()

    if request.method == "POST":
        exam_id = int(request.form["examination_id"])
        exam = Examination.query.get_or_404(exam_id)

        if not is_slot_creation_allowed(exam):
            flash("Slot creation is closed for this examination.", "danger")
            return redirect(url_for("examiner.slots"))

        slot_date = datetime.strptime(request.form["slot_date"], "%Y-%m-%d").date()
        start_time = datetime.strptime(request.form["start_time"], "%H:%M").time()
        end_time = datetime.strptime(request.form["end_time"], "%H:%M").time()
        capacity = int(request.form["max_capacity"])

        if capacity <= 0 or end_time <= start_time:
            flash("Invalid capacity or time range.", "danger")
            return redirect(url_for("examiner.slots"))

        new_slot = ExaminationSlot(
            examination_id=exam.id,
            examiner_id=current_user.id,
            slot_date=slot_date,
            start_time=start_time,
            end_time=end_time,
            max_capacity=capacity,
            available_seats=capacity,
            status="Available",
        )
        db.session.add(new_slot)
        db.session.commit()
        flash("Examination slot created.", "success")
        return redirect(url_for("examiner.slots"))

    my_slots = (
        ExaminationSlot.query.filter_by(examiner_id=current_user.id)
        .order_by(ExaminationSlot.slot_date.desc())
        .all()
    )
    slot_locks = {s.id: has_any_booking(s) for s in my_slots}

    return render_template(
        "examiner/slots.html",
        exams=all_exams,
        slots=my_slots,
        slot_locks=slot_locks,
    )


@examiner_bp.route("/slots/<int:slot_id>/edit", methods=["POST"])
@login_required
@role_required("Examiner")
def edit_slot(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    if slot.examiner_id != current_user.id:
        abort(403)

    if has_any_booking(slot):
        flash("Cannot update slot after student bookings have started.", "danger")
        return redirect(url_for("examiner.slots"))

    slot.slot_date = datetime.strptime(request.form["slot_date"], "%Y-%m-%d").date()
    slot.start_time = datetime.strptime(request.form["start_time"], "%H:%M").time()
    slot.end_time = datetime.strptime(request.form["end_time"], "%H:%M").time()
    new_cap = int(request.form["max_capacity"])
    slot.max_capacity = new_cap
    slot.available_seats = new_cap
    db.session.commit()
    flash("Slot updated successfully.", "success")
    return redirect(url_for("examiner.slots"))


@examiner_bp.route("/slots/<int:slot_id>/delete", methods=["POST"])
@login_required
@role_required("Examiner")
def delete_slot(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    if slot.examiner_id != current_user.id:
        abort(403)

    if has_any_booking(slot):
        flash("Cannot delete slot with existing student bookings.", "danger")
        return redirect(url_for("examiner.slots"))

    db.session.delete(slot)
    db.session.commit()
    flash("Slot removed.", "info")
    return redirect(url_for("examiner.slots"))


@examiner_bp.route("/slots/<int:slot_id>/students")
@login_required
@role_required("Examiner")
def slot_students(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    if slot.examiner_id != current_user.id:
        abort(403)

    bookings = [b for b in slot.bookings if b.status != "Cancelled"]
    return render_template("examiner/evaluate.html", slot=slot, bookings=bookings)


@examiner_bp.route("/bookings/<int:booking_id>/evaluate", methods=["POST"])
@login_required
@role_required("Examiner")
def evaluate_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    slot = booking.slot

    if slot.examiner_id != current_user.id:
        abort(403)

    marks = float(request.form["marks_obtained"])
    remarks = request.form.get("remarks", "").strip()
    max_marks = slot.examination.maximum_marks

    if marks < 0 or marks > max_marks:
        flash(f"Marks must be between 0 and {max_marks}.", "danger")
        return redirect(url_for("examiner.slot_students", slot_id=slot.id))

    if booking.evaluation:
        booking.evaluation.marks_obtained = marks
        booking.evaluation.remarks = remarks
        booking.evaluation.examiner_id = current_user.id
        booking.evaluation.evaluated_at = datetime.now()
    else:
        ev = Evaluation(
            booking_id=booking.id,
            examiner_id=current_user.id,
            marks_obtained=marks,
            remarks=remarks,
        )
        db.session.add(ev)

    booking.status = "Completed"
    db.session.commit()
    flash("Evaluation saved successfully.", "success")
    return redirect(url_for("examiner.slot_students", slot_id=slot.id))