def log_action(cursor, librarian_id, action, description=None):
    cursor.execute(
        "INSERT INTO audit_logs (librarian_id, action, description) VALUES (%s, %s, %s)",
        (librarian_id, action, description)
    )
