# City Central Library Management System

## 1. Project Overview

The City Central Library Management System is a locally operated software application designed to manage library activities efficiently. It uses Python Flask for the application and MySQL for database management.

## 2. Project Objectives

The main objectives are:

1. To maintain accurate records of library books.
2. To manage library member information.
3. To record book issuing and returning activities.
4. To track available and total book copies.
5. To maintain librarian and staff records.
6. To maintain an audit log of administrative activities.
7. To reduce manual record-keeping and improve data accuracy.

## 3. Project Scope

The system will provide the following facilities:

- Librarian and authorized staff access.
- Book record management.
- Member record management.
- Book issue and return management.
- Loan status tracking.
- Book availability tracking.
- Administrative activity logging.

The system will operate locally using Flask and MySQL. Members will only exist as records in the database and will not have login accounts.

## 4. Functional Requirements

1. The system shall allow authorized librarians to log in.
2. The system shall allow staff to add, view, update and manage book records.
3. The system shall allow staff to register and manage library members.
4. The system shall allow staff to issue books to registered members.
5. The system shall allow staff to record returned books.
6. The system shall maintain loan issue dates and due dates.
7. The system shall track issued, returned and overdue loans.
8. The system shall maintain total and available book copies.
9. The system shall maintain audit logs of staff activities.
10. The system shall prevent unauthorized access to administrative functions.

## 5. Non-Functional Requirements

1. Security: Passwords must be stored as secure password hashes.
2. Reliability: Database records should remain consistent.
3. Performance: Common library operations should execute efficiently.
4. Usability: The interface should be simple and understandable.
5. Maintainability: The application code should be organized and easy to maintain.
6. Data Integrity: Primary keys and foreign keys should maintain valid relationships.
7. Local Operation: The application should run locally without depending on external APIs or websites.

## 6. System Users

### Librarian / Administrator
- Manage library books.
- Manage member records.
- Issue and return books.
- View loan records.
- Review audit logs.
- Manage authorized staff access.

### Library Staff
- Perform library operations according to assigned permissions.
- Manage book and member records if authorized.
- Process book issuing and returns if authorized.

### Members
- Members are stored as library records.
- Members do not log in to the system.
- Members do not have administrative permissions.
