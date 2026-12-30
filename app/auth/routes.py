from flask import Blueprint, request, redirect, url_for, flash, session, render_template
from werkzeug.security import check_password_hash
from app.db import get_db_connection

auth = Blueprint("auth", __name__)

@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.", "danger")
            return redirect(url_for("auth.login"))

        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT librarian_id, name, username, password_hash, role FROM librarians WHERE username = %s",
                    (username,)
                )
                librarian = cursor.fetchone()
        finally:
            conn.close()

        if librarian and check_password_hash(librarian["password_hash"], password):
            session.clear()
            session["librarian_id"] = librarian["librarian_id"]
            session["name"] = librarian["name"]
            session["role"] = librarian["role"]
            flash("Login successful!", "success")
            return redirect(url_for("dashboard.index"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")

@auth.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


