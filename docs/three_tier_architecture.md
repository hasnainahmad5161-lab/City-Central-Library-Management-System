# Three-Tier System Architecture

## 1. Introduction

The City Central Library Management System follows a Three-Tier Architecture. This architecture separates the user interface, application processing and database management into three independent layers.

## 2. Presentation Layer (Staff Access Layer)

This is the user interface through which authorized librarians and staff interact with the system.

Responsibilities:
- Display the login page.
- Display the administrative dashboard.
- Provide forms for book management.
- Provide forms for member management.
- Display loan records.
- Provide book issuing and returning interfaces.
- Display relevant system information.

## 3. Application Layer

The Application Layer is developed using Python Flask. It processes requests received from the Presentation Layer and communicates with the Database Layer.

Responsibilities:
- Authenticate librarians and authorized staff.
- Enforce user roles and permissions.
- Process book management operations.
- Process member registration and management.
- Handle book issuing and returning.
- Calculate and update book availability.
- Manage loan records.
- Record administrative activities in audit logs.
- Validate user input and business rules.

## 4. Database Layer

The Database Layer uses MySQL to store and manage all library information.

The database contains five tables:

1. librarians
2. members
3. books
4. loans
5. audit_logs

Responsibilities:
- Store librarian and staff information.
- Store member records.
- Store book information.
- Store book loan and return records.
- Store administrative activity logs.
- Maintain primary key and foreign key relationships.
- Maintain data integrity.

## 5. System Communication

The three layers communicate in the following sequence:

1. Authorized staff interact with the Presentation Layer.
2. The Presentation Layer sends requests to the Flask Application Layer.
3. The Application Layer validates requests and processes business logic.
4. The Application Layer communicates with the MySQL Database Layer.
5. The Database Layer returns the requested data.
6. The Application Layer processes the result.
7. The Presentation Layer displays the response to staff.

## 6. Architecture Diagram

Presentation Layer
        |
        v
Flask Application Layer
        |
        v
MySQL Database Layer

## 7. Local Deployment

The system will run locally on the library computer using Python Flask and MySQL. It will not depend on external websites or online APIs.
