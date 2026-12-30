from flask import request, render_template, session
from app.db import get_db_connection
from app.auth.decorators import login_required
from app.audit import log_action
from app.members import members
import pymysql


@members.route("/")
@login_required
def list_members():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            search = request.args.get("search", "").strip()
            status = request.args.get("status", "").strip()
            member_type = request.args.get("member_type", "").strip()

            cursor.execute("""
                SELECT * FROM members
                WHERE (name LIKE %s OR email LIKE %s OR phone LIKE %s)
                AND (%s = '' OR membership_status = %s)
                AND (%s = '' OR member_type = %s)
                ORDER BY member_id DESC
            """, (
                f"%{search}%", f"%{search}%", f"%{search}%",
                status, status, member_type, member_type
            ))
            all_members = cursor.fetchall()

        return render_template(
            "members.html",
            members=all_members,
            search=search,
            status=status,
            member_type=member_type
        )
    except Exception:
        return {"error": "Unable to load members."}, 500
    finally:
        conn.close()


@members.route("/add", methods=["POST"])
@login_required
def add_member():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()
    member_type = request.form.get("member_type", "General")
    status = request.form.get("membership_status", "Active")

    if not name:
        return {"error": "Member name is required."}, 400
    if member_type not in ("Student", "Teacher", "General"):
        return {"error": "Invalid member type."}, 400
    if status not in ("Active", "Inactive"):
        return {"error": "Invalid membership status."}, 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO members
                (name, phone, email, address, member_type, membership_status)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (
                name, phone or None, email or None, address or None,
                member_type, status
            ))
            member_id = cursor.lastrowid
            log_action(
                cursor,
                session["librarian_id"],
                "MEMBER_ADDED",
                f"Added member: {name} (ID: {member_id})"
            )
        conn.commit()
        return {"message": "Member added successfully."}, 201
    except pymysql.err.IntegrityError:
        conn.rollback()
        return {"error": "Email already exists."}, 409
    except Exception:
        conn.rollback()
        return {"error": "Unable to add member."}, 500
    finally:
        conn.close()


@members.route("/update/<int:member_id>", methods=["POST"])
@login_required
def update_member(member_id):
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()
    member_type = request.form.get("member_type", "General")
    status = request.form.get("membership_status", "Active")

    if not name:
        return {"error": "Member name is required."}, 400
    if member_type not in ("Student", "Teacher", "General"):
        return {"error": "Invalid member type."}, 400
    if status not in ("Active", "Inactive"):
        return {"error": "Invalid membership status."}, 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE members SET name=%s, phone=%s, email=%s,
                address=%s, member_type=%s, membership_status=%s
                WHERE member_id=%s
            """, (
                name, phone or None, email or None, address or None,
                member_type, status, member_id
            ))
            if cursor.rowcount == 0:
                cursor.execute(
                    "SELECT member_id FROM members WHERE member_id=%s",
                    (member_id,)
                )
                if not cursor.fetchone():
                    conn.rollback()
                    return {"error": "Member not found."}, 404

            log_action(
                cursor,
                session["librarian_id"],
                "MEMBER_UPDATED",
                f"Updated member: {name} (ID: {member_id})"
            )
        conn.commit()
        return {"message": "Member updated successfully."}, 200
    except pymysql.err.IntegrityError:
        conn.rollback()
        return {"error": "Email already exists."}, 409
    except Exception:
        conn.rollback()
        return {"error": "Unable to update member."}, 500
    finally:
        conn.close()


@members.route("/delete/<int:member_id>", methods=["POST"])
@login_required
def delete_member(member_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT name FROM members WHERE member_id=%s",
                (member_id,)
            )
            member = cursor.fetchone()

            if not member:
                conn.rollback()
                return {"error": "Member not found."}, 404

            cursor.execute(
                "DELETE FROM members WHERE member_id=%s", (member_id,)
            )

            log_action(
                cursor,
                session["librarian_id"],
                "MEMBER_DELETED",
                f"Deleted member: {member['name']} (ID: {member_id})"
            )
        conn.commit()
        return {"message": "Member deleted successfully."}, 200
    except Exception:
        conn.rollback()
        return {"error": "Unable to delete member. Check loan records."}, 409
    finally:
        conn.close()


@members.route("/history/<int:member_id>")
@login_required
def member_history(member_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT l.loan_id, b.title, l.issue_date, l.due_date,
                       l.return_date, l.status
                FROM loans l
                JOIN books b ON b.book_id = l.book_id
                WHERE l.member_id=%s
                ORDER BY l.issue_date DESC
            """, (member_id,))
            history = cursor.fetchall()
        return {"history": history}, 200
    finally:
        conn.close()
