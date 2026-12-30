# System Workflow Design

## 1. Login Workflow

1. The librarian opens the local library management application.
2. The system displays the login page.
3. The librarian enters a username and password.
4. The application verifies the credentials.
5. If credentials are correct, the system opens the staff dashboard.
6. If credentials are incorrect, an error message is displayed.

## 2. Book Management Workflow

1. Authorized staff opens the book management section.
2. Staff can add a new book.
3. Staff can view existing book records.
4. Staff can update book information.
5. The system stores book information in the MySQL database.

## 3. Member Management Workflow

1. Staff opens the member management section.
2. Staff registers a new library member.
3. Staff can view and update member information.
4. Member records are stored in the database.
5. Members do not receive system login accounts.

## 4. Book Issuing Workflow

1. Staff selects a registered member.
2. Staff selects an available book.
3. The application checks book availability.
4. If a copy is available, staff records the issue date and due date.
5. A new loan record is stored in the loans table.
6. The available book copies are decreased by one.
7. The activity is recorded in the audit logs.

## 5. Book Returning Workflow

1. Staff searches for the active loan record.
2. Staff selects the book being returned.
3. The application records the return date.
4. The loan status is changed to Returned.
5. Available book copies are increased by one.
6. The return activity is recorded in the audit logs.

## 6. Overdue Loan Workflow

1. The application checks active loan due dates.
2. If the due date has passed and the book has not been returned, the loan is identified as overdue.
3. The loan status is updated to Overdue.
4. Staff can view overdue loan records.

## 7. Audit Log Workflow

1. An authorized staff member performs an administrative activity.
2. The application records the activity.
3. The activity description and librarian ID are stored in the audit_logs table.
4. The administrator can review recorded activities.

## 8. System End Workflow

1. Staff completes library operations.
2. Staff logs out of the application.
3. The system ends the authenticated session.
