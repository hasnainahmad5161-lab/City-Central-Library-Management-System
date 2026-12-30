# Entity Relationship Diagram

## Tables and Relationships

1. LIBRARIANS
   - librarian_id (Primary Key)
   - name
   - role (Administrator / Staff)
   - username
   - password_hash
   - created_at

2. MEMBERS
   - member_id (Primary Key)
   - name
   - role (Administrator / Staff)
   - phone
   - email
   - address
   - created_at

3. BOOKS
   - book_id (Primary Key)
   - isbn
   - title
   - author
   - publisher
   - category
   - total_copies
   - available_copies
   - created_at

4. LOANS
   - loan_id (Primary Key)
   - member_id (Foreign Key)
   - book_id (Foreign Key)
   - librarian_id (Foreign Key)
   - issue_date
   - due_date
   - return_date
   - status

5. AUDIT_LOGS
   - log_id (Primary Key)
   - librarian_id (Foreign Key)
   - action
   - description
   - created_at

## Relationships

- One librarian can manage many loans.
- One librarian can perform many audit log entries.
- One member can have many loans.
- One book can appear in many loan records.

