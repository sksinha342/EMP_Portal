from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from app import db
from app.models import ExaminerProfile, User

auth_bp = Blueprint("auth", __name__)


def redirect_by_role(user):
    if user.role == "Admin":
        return redirect(url_for("admin.dashboard"))
    elif user.role == "Examiner":
        return redirect(url_for("examiner.dashboard"))
    return redirect(url_for("student.dashboard"))


@auth_bp.route("/")
def home():
    if current_user.is_authenticated:
        return redirect_by_role(current_user)
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("auth.login"))

        if not user.is_active:
            flash("Your account is deactivated. Contact Admin.", "danger")
            return redirect(url_for("auth.login"))

        if user.role == "Examiner":
            if not user.examiner_profile or user.examiner_profile.status != "Approved":
                flash("Examiner account is pending Admin approval.", "warning")
                return redirect(url_for("auth.login"))

        login_user(user)
        flash(f"Welcome back, {user.name}!", "success")
        return redirect_by_role(user)

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    if request.method == "POST":
        role = request.form.get("role", "Student")
        if role not in ["Student", "Examiner"]:
            flash("Invalid role selected.", "danger")
            return redirect(url_for("auth.register"))

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if User.query.filter_by(email=email).first():
            flash("Email is already registered.", "warning")
            return redirect(url_for("auth.register"))

        user = User(name=name, email=email, role=role, is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        if role == "Examiner":
            department = request.form.get("department", "").strip()
            contact = request.form.get("contact_details", "").strip()
            profile = ExaminerProfile(
                user_id=user.id,
                department=department or "General",
                contact_details=contact,
                status="Pending",
            )
            db.session.add(profile)
            db.session.commit()
            flash("Examiner registered! Wait for Admin approval before logging in.", "info")
        else:
            db.session.commit()
            flash("Student registered successfully! Please log in.", "success")

        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.", "info")
    return redirect(url_for("auth.login"))