from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from flask import request, session, render_template
from app.db import get_db_connection
from app.auth.decorators import login_required
from app.loans import loans
from app.audit import log_action

FINE_PER_DAY = 20
LOAN_DAYS = 14


@loans.route("/")
@login_required
def list_loans():
    conn = get_db_connection()
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    try:
        conditions = []
        params = []

        if search:
            conditions.append(
                "(m.name LIKE %s OR b.title LIKE %s OR CAST(l.loan_id AS CHAR) LIKE %s)"
            )
            pattern = f"%{search}%"
            params.extend([pattern, pattern, pattern])

        if status == "Overdue":
            conditions.append("l.status='Issued' AND l.due_date < CURDATE()")
        elif status in ("Issued", "Returned"):
            conditions.append("l.status=%s")
            params.append(status)

        where_clause = (
            " WHERE " + " AND ".join(conditions) if conditions else ""
        )

        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT l.*, m.name AS member_name,
                       b.title AS book_title,
                       CASE
                           WHEN l.status='Issued' AND l.due_date < CURDATE()
                           THEN 'Overdue'
                           ELSE l.status
                       END AS display_status,
                       GREATEST(
                           DATEDIFF(
                               COALESCE(l.return_date, CURDATE()),
                               l.due_date
                           ), 0
                       ) AS overdue_days,
                       GREATEST(
                           DATEDIFF(
                               COALESCE(l.return_date, CURDATE()),
                               l.due_date
                           ), 0
                       ) * %s AS calculated_fine,
                       fr.fine_id,
                       COALESCE(fr.fine_amount, 0) AS fine_amount,
                       COALESCE(fr.paid_amount, 0) AS paid_amount,
                       GREATEST(
                           COALESCE(fr.fine_amount, 0) -
                           COALESCE(fr.paid_amount, 0), 0
                       ) AS pending_amount,
                       COALESCE(fr.payment_status, 'No Fine') AS payment_status
                FROM loans l
                JOIN members m ON l.member_id=m.member_id
                JOIN books b ON l.book_id=b.book_id
                LEFT JOIN fine_records fr ON fr.loan_id=l.loan_id
            """ + where_clause + " ORDER BY l.loan_id DESC",
                tuple([FINE_PER_DAY] + params))

            all_loans = cursor.fetchall()

            cursor.execute(
                "SELECT member_id, name FROM members "
                "WHERE membership_status='Active' ORDER BY name"
            )
            members = cursor.fetchall()

            cursor.execute("""
                SELECT book_id, title, available_copies
                FROM books
                WHERE available_copies > 0 AND is_archived=0 AND is_deleted=0
                ORDER BY title
            """)
            books = cursor.fetchall()

            cursor.execute("""
                SELECT fp.payment_id,
                       fp.fine_id,
                       fp.amount_paid,
                       fp.payment_method,
                       fp.payment_date,
                       l.name AS received_by_name,
                       fr.loan_id,
                       m.name AS member_name,
                       b.title AS book_title
                FROM fine_payments fp
                JOIN librarians l
                    ON fp.received_by = l.librarian_id
                JOIN fine_records fr
                    ON fp.fine_id = fr.fine_id
                JOIN loans ln
                    ON fr.loan_id = ln.loan_id
                JOIN members m
                    ON ln.member_id = m.member_id
                JOIN books b
                    ON ln.book_id = b.book_id
                ORDER BY fp.payment_date DESC
            """)
            payment_history = cursor.fetchall()

            return render_template(
                "loans.html",
                loans=all_loans,
                members=members,
                books=books,
                payment_history=payment_history,
                today=str(date.today()),
                due_date=str(date.today() + timedelta(days=LOAN_DAYS)),
                search=search,
                status=status
            ), 200

    except Exception:
        return {"error": "Unable to load loans."}, 500
    finally:
        conn.close()


@loans.route("/issue", methods=["POST"])
@login_required
def issue_book():
    member_id = request.form.get("member_id", type=int)
    book_id = request.form.get("book_id", type=int)

    if not member_id or not book_id:
        return {"error": "Member ID and Book ID are required."}, 400

    issue_date = date.today()
    due_date = issue_date + timedelta(days=LOAN_DAYS)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT membership_status
                FROM members
                WHERE member_id=%s
                FOR UPDATE
            """, (member_id,))
            member = cursor.fetchone()

            if not member:
                conn.rollback()
                return {"error": "Member not found."}, 404

            if member["membership_status"] != "Active":
                conn.rollback()
                return {"error": "Inactive member cannot borrow books."}, 400

            cursor.execute("""
                SELECT available_copies
                FROM books
                WHERE book_id=%s AND is_archived=0 AND is_deleted=0
                FOR UPDATE
            """, (book_id,))
            book = cursor.fetchone()

            if not book or book["available_copies"] < 1:
                conn.rollback()
                return {"error": "Book unavailable or not found."}, 400

            cursor.execute("""
                INSERT INTO loans
                (member_id, book_id, librarian_id, issue_date, due_date, status)
                VALUES (%s,%s,%s,%s,%s,'Issued')
            """, (
                member_id, book_id, session["librarian_id"],
                issue_date, due_date
            ))

            loan_id = cursor.lastrowid

            cursor.execute("""
                UPDATE books
                SET available_copies=available_copies-1
                WHERE book_id=%s
            """, (book_id,))

            log_action(
                cursor, session["librarian_id"], "Issue Book",
                f"Loan ID: {loan_id}, Book ID: {book_id}, Member ID: {member_id}"
            )

        conn.commit()
        return {
            "message": "Book issued successfully.",
            "loan_id": loan_id,
            "issue_date": str(issue_date),
            "due_date": str(due_date)
        }, 201

    except Exception as e:
        conn.rollback()
        print("ISSUE BOOK ERROR:", repr(e))
        return {"error": str(e)}, 400
    finally:
        conn.close()


@loans.route("/return/<int:loan_id>", methods=["POST"])
@login_required
def return_book(loan_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT book_id, status, due_date
                FROM loans
                WHERE loan_id=%s
                FOR UPDATE
            """, (loan_id,))
            loan = cursor.fetchone()

            if not loan:
                conn.rollback()
                return {"error": "Loan not found."}, 404

            if loan["status"] == "Returned":
                conn.rollback()
                return {"error": "Book already returned."}, 400

            return_date = date.today()
            overdue_days = max((return_date - loan["due_date"]).days, 0)
            fine_amount = overdue_days * FINE_PER_DAY

            cursor.execute("""
                UPDATE loans
                SET return_date=%s, status='Returned'
                WHERE loan_id=%s
            """, (return_date, loan_id))

            cursor.execute("""
                UPDATE books
                SET available_copies=available_copies+1
                WHERE book_id=%s
            """, (loan["book_id"],))

            if fine_amount > 0:
                cursor.execute("""
                    INSERT INTO fine_records
                    (loan_id, overdue_days, fine_amount, paid_amount, payment_status)
                    VALUES (%s,%s,%s,0,'Pending')
                    ON DUPLICATE KEY UPDATE
                        overdue_days=VALUES(overdue_days),
                        fine_amount=VALUES(fine_amount),
                        payment_status=CASE
                            WHEN paid_amount >= VALUES(fine_amount) THEN 'Paid'
                            WHEN paid_amount > 0 THEN 'Partially Paid'
                            ELSE 'Pending'
                        END
                """, (loan_id, overdue_days, fine_amount))

            log_action(
                cursor, session["librarian_id"], "Return Book",
                f"Loan ID: {loan_id}, Fine: Rs. {fine_amount}"
            )

        conn.commit()
        return {
            "message": "Book returned successfully.",
            "overdue_days": overdue_days,
            "fine_amount": float(fine_amount)
        }, 200

    except Exception:
        conn.rollback()
        return {"error": "Unable to return book."}, 500
    finally:
        conn.close()


@loans.route("/fine/pay/<int:fine_id>", methods=["POST"])
@login_required
def pay_fine(fine_id):
    try:
        amount = Decimal(request.form.get("amount_paid", "0"))
        payment_method = request.form.get("payment_method", "Cash").strip()

        if not amount.is_finite() or amount <= 0:
            return {"error": "Enter a valid payment amount."}, 400

        if payment_method not in ("Cash", "Bank Transfer", "Card"):
            return {"error": "Invalid payment method."}, 400

        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT fine_amount, paid_amount
                    FROM fine_records
                    WHERE fine_id=%s
                    FOR UPDATE
                """, (fine_id,))
                fine = cursor.fetchone()

                if not fine:
                    conn.rollback()
                    return {"error": "Fine record not found."}, 404

                total_fine = Decimal(str(fine["fine_amount"]))
                already_paid = Decimal(str(fine["paid_amount"]))
                pending = total_fine - already_paid

                if amount > pending:
                    conn.rollback()
                    return {"error": "Payment exceeds pending fine."}, 400

                new_paid = already_paid + amount
                remaining = total_fine - new_paid

                if remaining == 0:
                    payment_status = "Paid"
                elif new_paid > 0:
                    payment_status = "Partially Paid"
                else:
                    payment_status = "Pending"

                cursor.execute("""
                    INSERT INTO fine_payments
                    (fine_id, amount_paid, payment_method, received_by)
                    VALUES (%s, %s, %s, %s)
                """, (
                    fine_id, amount, payment_method,
                    session["librarian_id"]
                ))
                payment_id = cursor.lastrowid

                cursor.execute("""
                    UPDATE fine_records
                    SET paid_amount=%s, payment_status=%s
                    WHERE fine_id=%s
                """, (new_paid, payment_status, fine_id))

                log_action(
                    cursor,
                    session["librarian_id"],
                    "Fine Payment",
                    f"Fine ID: {fine_id}, Amount: Rs. {amount}"
                )

            conn.commit()
            return {
                "message": "Fine payment received successfully.",
                "receipt_number": payment_id,
                "fine_id": fine_id,
                "amount_received": float(amount),
                "payment_method": payment_method,
                "paid_amount": float(new_paid),
                "pending_amount": float(remaining),
                "payment_status": payment_status
            }, 200

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    except (InvalidOperation, ValueError):
        return {"error": "Invalid payment amount."}, 400
    except Exception:
        return {"error": "Unable to process fine payment."}, 500
