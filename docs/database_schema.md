# Database Schema

Database Name: library_management

## 1. LIBRARIANS Table

| Column | Data Type | Constraint |
|---|---|---|
| librarian_id | INT | Primary Key, Auto Increment |
| name | VARCHAR(100) | NOT NULL |
| role | ENUM | Administrator, Staff |
| username | VARCHAR(50) | NOT NULL, UNIQUE |
| password_hash | VARCHAR(255) | NOT NULL |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

## 2. MEMBERS Table

| Column | Data Type | Constraint |
|---|---|---|
| member_id | INT | Primary Key, Auto Increment |
| name | VARCHAR(100) | NOT NULL |
| role | ENUM | Administrator, Staff |
| phone | VARCHAR(20) | NULL |
| email | VARCHAR(120) | UNIQUE |
| address | VARCHAR(255) | NULL |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

## 3. BOOKS Table

| Column | Data Type | Constraint |
|---|---|---|
| book_id | INT | Primary Key, Auto Increment |
| isbn | VARCHAR(20) | UNIQUE |
| title | VARCHAR(200) | NOT NULL |
| author | VARCHAR(150) | NOT NULL |
| publisher | VARCHAR(150) | NULL |
| category | VARCHAR(100) | NULL |
| total_copies | INT | NOT NULL, DEFAULT 1 |
| available_copies | INT | NOT NULL, DEFAULT 1 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

## 4. LOANS Table

| Column | Data Type | Constraint |
|---|---|---|
| loan_id | INT | Primary Key, Auto Increment |
| member_id | INT | Foreign Key |
| book_id | INT | Foreign Key |
| librarian_id | INT | Foreign Key |
| issue_date | DATE | NOT NULL |
| due_date | DATE | NOT NULL |
| return_date | DATE | NULL |
| status | ENUM | Issued, Returned, Overdue |

## 5. AUDIT_LOGS Table

| Column | Data Type | Constraint |
|---|---|---|
| log_id | INT | Primary Key, Auto Increment |
| librarian_id | INT | Foreign Key |
| action | VARCHAR(100) | NOT NULL |
| description | TEXT | NULL |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP |

## Foreign Key Relationships

- loans.member_id references members.member_id
- loans.book_id references books.book_id
- loans.librarian_id references librarians.librarian_id
- audit_logs.librarian_id references librarians.librarian_id

Total Tables: 5

