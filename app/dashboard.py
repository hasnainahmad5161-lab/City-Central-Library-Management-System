
from flask import Blueprint, render_template
from app.db import get_db_connection
from app.auth.decorators import login_required

dashboard = Blueprint("dashboard", __name__)

FINE_PER_DAY = 20

@dashboard.route("/dashboard")
@login_required
def index():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    COALESCE(SUM(total_copies), 0) AS total_books,
                    COALESCE(SUM(available_copies), 0) AS available_books
                FROM books
                WHERE is_archived=0 AND is_deleted=0
            """)
            stats = cursor.fetchone()

            cursor.execute("SELECT COUNT(*) AS total_members FROM members")
            stats.update(cursor.fetchone())

            cursor.execute("""
                SELECT
                    COUNT(CASE WHEN status IN ('Issued','Overdue')
                        THEN 1 END) AS issued_books,
                    SUM(CASE WHEN status IN ('Issued','Overdue')
                        AND due_date < CURDATE() THEN 1 ELSE 0 END)
                        AS overdue_books,
                    COALESCE(SUM(
                        GREATEST(DATEDIFF(
                            COALESCE(return_date, CURDATE()), due_date
                        ), 0) * %s
                    ), 0) AS pending_fines
                FROM loans
            """, (FINE_PER_DAY,))
            stats.update(cursor.fetchone())

            cursor.execute("""
                SELECT a.action, a.description, a.created_at,
                       l.name AS librarian_name
                FROM audit_logs a
                LEFT JOIN librarians l
                ON a.librarian_id = l.librarian_id
                ORDER BY a.log_id DESC
                LIMIT 10
            """)
            activities = cursor.fetchall()

        return render_template(
            "dashboard.html",
            stats=stats,
            activities=activities
        )
    finally:
        conn.close()
