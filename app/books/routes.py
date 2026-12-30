from flask import request, render_template, session, redirect, flash
from app.db import get_db_connection
from app.auth.decorators import login_required, role_required
from app.books import books
from app.audit import log_action


@books.route("/", methods=["GET"])
@login_required
def list_books():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            search = request.args.get("search", "").strip()
            category_filter = request.args.get("category", "").strip()

            cursor.execute("""
                SELECT * FROM books
                WHERE is_archived=0 AND is_deleted=0
                AND (title LIKE %s OR author LIKE %s OR isbn LIKE %s)
                AND (%s = '' OR category = %s)
                ORDER BY book_id DESC
            """, (
                f"%{search}%", f"%{search}%", f"%{search}%",
                category_filter, category_filter
            ))
            all_books = cursor.fetchall()

            cursor.execute("""
                SELECT DISTINCT category FROM books
                WHERE is_deleted=0 AND category IS NOT NULL AND category != ''
                ORDER BY category
            """)
            categories = cursor.fetchall()

        return render_template(
            "books.html",
            books=all_books,
            search=search,
            categories=categories,
            category_filter=category_filter
        ), 200
    except Exception:
        return {"error": "Unable to load books."}, 500
    finally:
        conn.close()


@books.route("/add", methods=["POST"])
@login_required
def add_book():
    isbn = request.form.get("isbn", "").strip()
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    publisher = request.form.get("publisher", "").strip()
    category = request.form.get("category", "").strip()
    accession_number = request.form.get("accession_number", "").strip()
    rack_location = request.form.get("rack_location", "").strip()
    total_copies = request.form.get("total_copies", "1").strip()

    if not title or not author:
        return {"error": "Book title and author are required."}, 400

    try:
        total_copies = int(total_copies)
        if total_copies < 1:
            return {"error": "Total copies must be at least 1."}, 400
    except ValueError:
        return {"error": "Total copies must be a valid number."}, 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO books
                (isbn, title, author, publisher, category, total_copies,
                 available_copies, accession_number, rack_location)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                isbn or None, title, author, publisher or None,
                category or None, total_copies, total_copies,
                accession_number or None, rack_location or None
            ))
            log_action(
                cursor,
                session["librarian_id"],
                "BOOK_ADDED",
                f"Added book: {title}"
            )
        conn.commit()
        return {"message": "Book added successfully."}, 201
    except Exception:
        conn.rollback()
        return {"error": "Unable to add book. Check ISBN or accession number."}, 409
    finally:
        conn.close()


@books.route("/update/<int:book_id>", methods=["POST"])
@login_required
def update_book(book_id):
    isbn = request.form.get("isbn", "").strip()
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    publisher = request.form.get("publisher", "").strip()
    category = request.form.get("category", "").strip()
    accession_number = request.form.get("accession_number", "").strip()
    rack_location = request.form.get("rack_location", "").strip()
    total_copies = request.form.get("total_copies", "").strip()

    if not title or not author:
        return {"error": "Book title and author are required."}, 400

    try:
        total_copies = int(total_copies)
        if total_copies < 1:
            return {"error": "Total copies must be at least 1."}, 400
    except ValueError:
        return {"error": "Total copies must be a valid number."}, 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE books SET
                available_copies=available_copies + (%s - total_copies),
                isbn=%s, title=%s, author=%s, publisher=%s,
                category=%s, total_copies=%s,
                accession_number=%s, rack_location=%s
                WHERE book_id=%s
                AND available_copies + (%s - total_copies) >= 0
            """, (
                total_copies,
                isbn or None, title, author, publisher or None,
                category or None, total_copies,
                accession_number or None, rack_location or None,
                book_id, total_copies
            ))
            if cursor.rowcount == 0:
                conn.rollback()
                return {"error": "Book not found or copy count is invalid."}, 400

            log_action(
                cursor,
                session["librarian_id"],
                "BOOK_UPDATED",
                f"Updated book ID: {book_id}"
            )
        conn.commit()
        return {"message": "Book updated successfully."}, 200
    except Exception:
        conn.rollback()
        return {"error": "Unable to update book. Check ISBN or accession number."}, 409
    finally:
        conn.close()


@books.route("/delete/<int:book_id>", methods=["POST"])
@login_required
def delete_book(book_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT title FROM books
                WHERE book_id=%s AND is_archived=0
                FOR UPDATE
            """, (book_id,))
            book = cursor.fetchone()

            if not book:
                conn.rollback()
                return {"error": "Book not found."}, 404

            cursor.execute("""
                SELECT COUNT(*) AS active_loans
                FROM loans
                WHERE book_id=%s AND return_date IS NULL
            """, (book_id,))
            active = cursor.fetchone()

            if active["active_loans"] > 0:
                conn.rollback()
                return {
                    "error": "This book is currently issued. Return it before archiving."
                }, 409

            cursor.execute("""
                UPDATE books SET is_archived=1
                WHERE book_id=%s
            """, (book_id,))

            log_action(
                cursor,
                session["librarian_id"],
                "BOOK_ARCHIVED",
                f"Archived book: {book['title']} (ID: {book_id})"
            )

        conn.commit()
        return {"message": "Book archived successfully. Its history has been preserved."}, 200

    except Exception as e:
        conn.rollback()
        print("BOOK ARCHIVE ERROR:", repr(e))
        return {"error": "Unable to archive book."}, 500
    finally:
        conn.close()


@books.route("/history/<int:book_id>")
@login_required
def book_history(book_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT l.loan_id,
                       m.name AS member_name,
                       b.title AS book_title,
                       l.issue_date,
                       l.due_date,
                       l.return_date,
                       l.status,
                       lib.name AS issued_by
                FROM loans l
                JOIN members m ON m.member_id = l.member_id
                JOIN books b ON b.book_id = l.book_id
                LEFT JOIN librarians lib ON lib.librarian_id = l.librarian_id
                WHERE l.book_id = %s
                ORDER BY l.issue_date DESC
            """, (book_id,))
            history = cursor.fetchall()

        return {"history": history}, 200
    except Exception:
        return {"error": "Unable to load book issue history."}, 500
    finally:
        conn.close()


@books.route("/archived-history")
@login_required
def archived_history():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT book_id, isbn, title, author, publisher,
                       category, total_copies, accession_number,
                       rack_location
                FROM books
                WHERE is_archived=1 AND is_deleted=0
                ORDER BY book_id DESC
            """)
            archived_books = cursor.fetchall()

            cursor.execute("""
                SELECT b.book_id, b.title AS book_title,
                       l.loan_id, m.name AS member_name,
                       l.issue_date, l.due_date, l.return_date,
                       l.status,
                       COALESCE(fr.fine_amount, 0) AS fine_amount,
                       COALESCE(fr.paid_amount, 0) AS paid_amount,
                       COALESCE(fr.payment_status, 'No Fine') AS payment_status
                FROM books b
                JOIN loans l ON l.book_id=b.book_id
                JOIN members m ON m.member_id=l.member_id
                LEFT JOIN fine_records fr ON fr.loan_id=l.loan_id
                WHERE b.is_archived=1
                ORDER BY l.issue_date DESC
            """)
            issue_history = cursor.fetchall()

            cursor.execute("""
                SELECT b.title AS book_title,
                       m.name AS member_name,
                       fp.payment_id, fp.amount_paid,
                       fp.payment_method, fp.payment_date,
                       lib.name AS received_by_name
                FROM fine_payments fp
                JOIN fine_records fr ON fr.fine_id=fp.fine_id
                JOIN loans l ON l.loan_id=fr.loan_id
                JOIN books b ON b.book_id=l.book_id
                JOIN members m ON m.member_id=l.member_id
                LEFT JOIN librarians lib
                    ON lib.librarian_id=fp.received_by
                WHERE b.is_archived=1
                ORDER BY fp.payment_date DESC
            """)
            payment_history = cursor.fetchall()

        return render_template(
            "archived_history.html",
            archived_books=archived_books,
            issue_history=issue_history,
            payment_history=payment_history
        ), 200

    except Exception as e:
        print("ARCHIVED HISTORY ERROR:", repr(e))
        return {"error": "Unable to load archived book history."}, 500
    finally:
        conn.close()


@books.route("/restore/<int:book_id>", methods=["POST"])
@login_required
def restore_book(book_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT title FROM books
                WHERE book_id=%s AND is_archived=1 AND is_deleted=0
                FOR UPDATE
            """, (book_id,))
            book = cursor.fetchone()

            if not book:
                conn.rollback()
                return {"error": "Archived book not found."}, 404

            cursor.execute("""
                UPDATE books
                SET is_archived=0
                WHERE book_id=%s AND is_archived=1 AND is_deleted=0
            """, (book_id,))

            log_action(
                cursor,
                session["librarian_id"],
                "BOOK_RESTORED",
                f"Restored book: {book['title']} (ID: {book_id})"
            )

        conn.commit()
        return redirect("/books/archived-history")

    except Exception as e:
        conn.rollback()
        print("BOOK RESTORE ERROR:", repr(e))
        return {"error": "Unable to restore book."}, 500
    finally:
        conn.close()


@books.route("/permanent-delete/<int:book_id>", methods=["POST"])
@role_required("Administrator")
def permanent_delete_book(book_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT title FROM books
                WHERE book_id=%s AND is_archived=1 AND is_deleted=0
                FOR UPDATE
            """, (book_id,))
            book = cursor.fetchone()

            if not book:
                conn.rollback()
                return {"error": "Archived book not found."}, 404

            cursor.execute("""
                SELECT
                    COALESCE(SUM(fr.fine_amount), 0) AS total_fine,
                    COALESCE(SUM(fr.paid_amount), 0) AS paid_fine,
                    COALESCE(SUM(
                        GREATEST(fr.fine_amount-fr.paid_amount, 0)
                    ), 0) AS remaining_fine
                FROM loans l
                LEFT JOIN fine_records fr ON fr.loan_id=l.loan_id
                WHERE l.book_id=%s
            """, (book_id,))
            totals = cursor.fetchone()

            log_action(
                cursor,
                session["librarian_id"],
                "BOOK_PERMANENTLY_DELETED",
                (
                    f"Removed book from catalogue: {book['title']} "
                    f"(ID: {book_id}); Total fine: {totals['total_fine']}; "
                    f"Paid: {totals['paid_fine']}; "
                    f"Remaining: {totals['remaining_fine']}. "
                    "Historical loan and payment records preserved."
                )
            )

            cursor.execute("""
                UPDATE books
                SET is_deleted=1
                WHERE book_id=%s AND is_archived=1 AND is_deleted=0
            """, (book_id,))

        conn.commit()
        flash("Book permanently removed from the catalogue. Historical records have been preserved.", "success")
        return redirect("/books/archived-history")

    except Exception as e:
        conn.rollback()
        print("BOOK PERMANENT DELETE ERROR:", repr(e))
        return {"error": "Unable to permanently delete book."}, 500
    finally:
        conn.close()


@books.route("/archived-history/<int:book_id>/details")
@login_required
def archived_book_details(book_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT book_id, title, author, isbn
                FROM books
                WHERE book_id=%s AND is_archived=1 AND is_deleted=0
            """, (book_id,))
            book = cursor.fetchone()

            if not book:
                return {"error": "Archived book not found."}, 404

            cursor.execute("""
                SELECT l.loan_id, m.name AS member_name,
                       l.issue_date, l.due_date, l.return_date, l.status,
                       COALESCE(fr.fine_amount, 0) AS fine_amount,
                       COALESCE(fr.paid_amount, 0) AS paid_amount,
                       GREATEST(
                           COALESCE(fr.fine_amount, 0) -
                           COALESCE(fr.paid_amount, 0), 0
                       ) AS remaining_fine,
                       COALESCE(fr.payment_status, 'No Fine') AS payment_status,
                       lib.name AS issued_by
                FROM loans l
                JOIN members m ON m.member_id=l.member_id
                LEFT JOIN fine_records fr ON fr.loan_id=l.loan_id
                LEFT JOIN librarians lib ON lib.librarian_id=l.librarian_id
                WHERE l.book_id=%s
                ORDER BY l.issue_date DESC
            """, (book_id,))
            loans = cursor.fetchall()

            cursor.execute("""
                SELECT fp.payment_id, l.loan_id,
                       m.name AS member_name, fp.amount_paid,
                       fp.payment_method, fp.payment_date,
                       lib.name AS received_by
                FROM fine_payments fp
                JOIN fine_records fr ON fr.fine_id=fp.fine_id
                JOIN loans l ON l.loan_id=fr.loan_id
                JOIN members m ON m.member_id=l.member_id
                LEFT JOIN librarians lib ON lib.librarian_id=fp.received_by
                WHERE l.book_id=%s
                ORDER BY fp.payment_date DESC
            """, (book_id,))
            payments = cursor.fetchall()

            cursor.execute("""
                SELECT COALESCE(SUM(fr.fine_amount), 0) AS total_fine,
                       COALESCE(SUM(fr.paid_amount), 0) AS paid_fine,
                       COALESCE(SUM(
                           GREATEST(fr.fine_amount-fr.paid_amount, 0)
                       ), 0) AS remaining_fine
                FROM loans l
                JOIN fine_records fr ON fr.loan_id=l.loan_id
                WHERE l.book_id=%s
            """, (book_id,))
            totals = cursor.fetchone()

        return {
            "book": book,
            "loans": loans,
            "payments": payments,
            "totals": totals
        }, 200

    except Exception as e:
        print("ARCHIVED BOOK DETAILS ERROR:", repr(e))
        return {"error": "Unable to load archived book details."}, 500
    finally:
        conn.close()

