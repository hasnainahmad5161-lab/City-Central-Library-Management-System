# Database Normalization

## First Normal Form (1NF)

All tables contain atomic values.
Each column stores a single value.
Each table has a primary key.
There are no repeating groups.

## Second Normal Form (2NF)

All tables satisfy 1NF.
Every non-key attribute depends on the whole primary key.
All tables use single-column primary keys, so there are no partial dependencies.

## Third Normal Form (3NF)

All tables satisfy 2NF.
Non-key attributes depend only on the primary key.
Member, book and librarian information is stored in separate tables.
Foreign keys establish relationships between tables.

## Conclusion

The Library Management System database is designed according to 1NF, 2NF and 3NF principles.
