from flask import Blueprint, request, render_template, Response
import csv
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from app.db import get_db_connection
from app.auth.decorators import login_required

reports = Blueprint("reports", __name__, url_prefix="/reports")


@reports.route("/", methods=["GET"])
@login_required
def reports_dashboard():
    conn = get_db_connection()

    try:
        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()

        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    (SELECT COALESCE(SUM(total_copies), 0) FROM books WHERE is_archived=0 AND is_deleted=0) AS total_books,
                    (SELECT COALESCE(SUM(available_copies), 0) FROM books WHERE is_archived=0 AND is_deleted=0) AS available_books,
                    (SELECT COUNT(*) FROM loans WHERE status = 'Issued') AS issued_books,
                    (SELECT COUNT(*) FROM loans WHERE status = 'Returned') AS returned_books,
                    (SELECT COUNT(*) FROM loans
                     WHERE status = 'Issued' AND due_date < CURDATE()) AS overdue_books,
                    (SELECT COUNT(*) FROM members) AS total_members,
                    (SELECT COALESCE(SUM(paid_amount), 0) FROM fine_records) AS fine_collected,
                    (SELECT COALESCE(SUM(fine_amount - paid_amount), 0)
                     FROM fine_records) AS pending_fine
            """)
            summary = cursor.fetchone()

            date_filter = ""
            params = []

            if start_date:
                date_filter += " AND l.issue_date >= %s"
                params.append(start_date)

            if end_date:
                date_filter += " AND l.issue_date <= %s"
                params.append(end_date)

            cursor.execute("""
                SELECT l.loan_id, m.name AS member_name,
                       b.title AS book_title, l.issue_date,
                       l.due_date, l.return_date, l.status
                FROM loans l
                JOIN members m ON m.member_id = l.member_id
                JOIN books b ON b.book_id = l.book_id
                WHERE 1=1
            """ + date_filter + " ORDER BY l.issue_date DESC", tuple(params))

            date_wise_loans = cursor.fetchall()

            cursor.execute("""
                SELECT fr.fine_id, fr.loan_id, m.name AS member_name,
                       b.title AS book_title, fr.fine_amount,
                       fr.paid_amount,
                       (fr.fine_amount - fr.paid_amount) AS pending_amount,
                       fr.payment_status
                FROM fine_records fr
                JOIN loans l ON l.loan_id = fr.loan_id
                JOIN members m ON m.member_id = l.member_id
                JOIN books b ON b.book_id = l.book_id
                ORDER BY fr.fine_id DESC
            """)
            fine_report = cursor.fetchall()

            cursor.execute("""
                SELECT librarian_id, username, name, role
                FROM librarians
                ORDER BY librarian_id
            """)
            librarians = cursor.fetchall()

            cursor.execute("""
                SELECT
                    a.log_id,
                    a.librarian_id,
                    COALESCE(lib.name, 'Unknown') AS librarian_name,
                    a.action,
                    a.description,
                    a.created_at
                FROM audit_logs a
                LEFT JOIN librarians lib
                    ON lib.librarian_id = a.librarian_id
                ORDER BY a.created_at DESC
                LIMIT 500
            """)
            activity_logs = cursor.fetchall()

        return render_template(
            "reports.html",
            summary=summary,
            date_wise_loans=date_wise_loans,
            fine_report=fine_report,
            librarians=librarians,
            activity_logs=activity_logs,
            start_date=start_date,
            end_date=end_date
        ), 200

    except Exception:
        return {"error": "Unable to generate reports."}, 500

    finally:
        conn.close()


@reports.route("/export/csv", methods=["GET"])
@login_required
def export_csv():
    conn = get_db_connection()

    try:
        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()

        date_filter = ""
        params = []

        if start_date:
            date_filter += " AND l.issue_date >= %s"
            params.append(start_date)

        if end_date:
            date_filter += " AND l.issue_date <= %s"
            params.append(end_date)

        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT l.loan_id, m.name AS member_name,
                       b.title AS book_title, l.issue_date,
                       l.due_date, l.return_date, l.status
                FROM loans l
                JOIN members m ON m.member_id = l.member_id
                JOIN books b ON b.book_id = l.book_id
                WHERE 1=1
            """ + date_filter + " ORDER BY l.issue_date DESC", tuple(params))

            records = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Loan ID", "Member", "Book",
            "Issue Date", "Due Date", "Return Date", "Status"
        ])

        for record in records:
            writer.writerow([
                record["loan_id"],
                record["member_name"],
                record["book_title"],
                record["issue_date"],
                record["due_date"],
                record["return_date"] or "",
                record["status"]
            ])

        return Response(
            output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition":
                "attachment; filename=library_loan_report.csv"
            }
        )

    except Exception:
        return {"error": "Unable to export CSV report."}, 500

    finally:
        conn.close()


@reports.route("/export/pdf", methods=["GET"])
@login_required
def export_pdf():
    conn = get_db_connection()

    try:
        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()

        date_filter = ""
        params = []

        if start_date:
            date_filter += " AND l.issue_date >= %s"
            params.append(start_date)

        if end_date:
            date_filter += " AND l.issue_date <= %s"
            params.append(end_date)

        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    (SELECT COALESCE(SUM(total_copies), 0) FROM books WHERE is_archived=0 AND is_deleted=0) AS total_books,
                    (SELECT COALESCE(SUM(available_copies), 0) FROM books WHERE is_archived=0 AND is_deleted=0) AS available_books,
                    (SELECT COUNT(*) FROM loans WHERE status = 'Issued') AS issued_books,
                    (SELECT COUNT(*) FROM loans WHERE status = 'Returned') AS returned_books,
                    (SELECT COUNT(*) FROM loans
                     WHERE status = 'Issued' AND due_date < CURDATE()) AS overdue_books,
                    (SELECT COUNT(*) FROM members) AS total_members,
                    (SELECT COALESCE(SUM(paid_amount), 0) FROM fine_records) AS fine_collected,
                    (SELECT COALESCE(SUM(fine_amount - paid_amount), 0)
                     FROM fine_records) AS pending_fine
            """)
            summary = cursor.fetchone()

            cursor.execute("""
                SELECT l.loan_id, m.name AS member_name,
                       b.title AS book_title, l.issue_date,
                       l.due_date, l.return_date, l.status
                FROM loans l
                JOIN members m ON m.member_id = l.member_id
                JOIN books b ON b.book_id = l.book_id
                WHERE 1=1
            """ + date_filter + " ORDER BY l.issue_date DESC", tuple(params))

            loans = cursor.fetchall()

        output = io.BytesIO()

        document = SimpleDocTemplate(
            output,
            pagesize=landscape(A4),
            rightMargin=25,
            leftMargin=25,
            topMargin=30,
            bottomMargin=30
        )

        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph(
            "City Central Library",
            styles["Title"]
        ))
        elements.append(Paragraph(
            "Library Management - Reports & Analytics",
            styles["Heading2"]
        ))
        elements.append(Spacer(1, 15))

        summary_data = [
            ["Library Summary", "Value"],
            ["Total Books", str(summary["total_books"])],
            ["Available Books", str(summary["available_books"])],
            ["Issued Books", str(summary["issued_books"])],
            ["Returned Books", str(summary["returned_books"])],
            ["Overdue Books", str(summary["overdue_books"])],
            ["Total Members", str(summary["total_members"])],
            ["Fine Collected", "Rs. " + str(summary["fine_collected"])],
            ["Pending Fine", "Rs. " + str(summary["pending_fine"])]
        ]

        summary_table = Table(summary_data, colWidths=[220, 150])
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e78")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
        ]))

        elements.append(summary_table)
        elements.append(Spacer(1, 20))
        elements.append(Paragraph("Date-Wise Loan Report", styles["Heading2"]))
        elements.append(Spacer(1, 8))

        loan_data = [[
            "Loan ID", "Member", "Book",
            "Issue Date", "Due Date", "Return Date", "Status"
        ]]

        for loan in loans:
            loan_data.append([
                str(loan["loan_id"]),
                Paragraph(escape(str(loan["member_name"])), styles["BodyText"]),
                Paragraph(escape(str(loan["book_title"])), styles["BodyText"]),
                str(loan["issue_date"]),
                str(loan["due_date"]),
                str(loan["return_date"] or "-"),
                str(loan["status"])
            ])

        loan_table = Table(
            loan_data,
            repeatRows=1,
            colWidths=[45, 110, 145, 85, 85, 85, 65]
        )

        loan_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e78")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#f1f4f8")])
        ]))

        elements.append(loan_table)
        document.build(elements)

        pdf_data = output.getvalue()
        output.close()

        return Response(
            pdf_data,
            mimetype="application/pdf",
            headers={
                "Content-Disposition":
                "attachment; filename=library_report.pdf"
            }
        )

    except Exception:
        return {"error": "Unable to export PDF report."}, 500

    finally:
        conn.close()
