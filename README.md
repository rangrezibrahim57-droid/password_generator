# Library Management System (Flask + MySQL)

Simple, beginner-friendly Library Management System built with:
- Python Flask
- MySQL (MySQL Workbench compatible)
- Basic HTML, CSS, JavaScript

## Project Structure

```text
library_management/
├── app.py
├── config.py
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── books.html
│   ├── students.html
│   ├── issue.html
├── static/
│   ├── style.css
│   └── script.js
└── README.md
```

## Features

### Authentication
- Register
- Login / Logout
- Password hashing (Werkzeug)
- Session management
- Role-based access (admin/student)
- Auto-create default admin if no admin exists

### Admin Features
- Dashboard (total books, students, issued, overdue, fine collected)
- Due-soon reminder count (books due in next 2 days)
- Add, edit, delete books
- Add students
- Issue book
- Return book
- Overdue books list
- Mark fine as paid
- Activity logging for major actions (book added, issued, returned, student profile updated)
- Admin settings page (fine per day, max books per student)
- CSV export (students, issued records, fine history)

### Student Features
- Login
- Student dashboard
- View available books with cover image
- View own issued books
- View due date
- View fine amount
- View profile-based details (register number, course, class)
- Update own phone number and password

### Automatic Logic
- Fine calculation from `settings.fine_per_day`
- Overdue detection (`today > due_date`)
- Book quantity decreases on issue
- Book quantity increases on return
- Max active books per student limit from settings
- Prevent issue if:
  - book stock is zero
  - student has unpaid fine

### Scalability Basics
- Basic pagination in key tables (10 rows per page)

## MySQL Setup (Workbench)

1. Open MySQL Workbench and connect to your server.
2. Run this SQL in a new SQL tab:
   ```sql
   CREATE DATABASE IF NOT EXISTS library_management_db;
   USE library_management_db;

   CREATE TABLE IF NOT EXISTS users (
       id INT AUTO_INCREMENT PRIMARY KEY,
       full_name VARCHAR(150) NULL,
       username VARCHAR(100) NOT NULL UNIQUE,
       register_number VARCHAR(50) NULL UNIQUE,
       course VARCHAR(120) NULL,
       class_name VARCHAR(80) NULL,
       year_semester VARCHAR(50) NULL,
       phone VARCHAR(20) NULL,
       is_active TINYINT(1) NOT NULL DEFAULT 1,
       email VARCHAR(150) NOT NULL UNIQUE,
       password_hash VARCHAR(255) NOT NULL,
       role ENUM('admin', 'student') NOT NULL DEFAULT 'student',
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
   );

   CREATE TABLE IF NOT EXISTS books (
       id INT AUTO_INCREMENT PRIMARY KEY,
       title VARCHAR(200) NOT NULL,
       author VARCHAR(150) NOT NULL,
       isbn VARCHAR(50) NOT NULL UNIQUE,
       quantity INT NOT NULL DEFAULT 0,
       image_url VARCHAR(500) NULL,
       description TEXT NULL,
        is_active TINYINT(1) NOT NULL DEFAULT 1,
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
   );

   CREATE TABLE IF NOT EXISTS issued_books (
       id INT AUTO_INCREMENT PRIMARY KEY,
       student_id INT NOT NULL,
       book_id INT NOT NULL,
       issue_date DATE NOT NULL,
       due_date DATE NOT NULL,
       returned_date DATE NULL,
       status ENUM('issued', 'overdue', 'returned') NOT NULL DEFAULT 'issued',
       fine_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
       is_paid TINYINT(1) NOT NULL DEFAULT 0,
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
       CONSTRAINT fk_issued_student FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
       CONSTRAINT fk_issued_book FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
   );

   CREATE TABLE IF NOT EXISTS settings (
       id INT AUTO_INCREMENT PRIMARY KEY,
       fine_per_day DECIMAL(10,2) NOT NULL DEFAULT 5.00,
       max_books_per_student INT NOT NULL DEFAULT 3,
       updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
   );

   CREATE TABLE IF NOT EXISTS activity_logs (
       id INT AUTO_INCREMENT PRIMARY KEY,
       user_id INT,
       action TEXT,
       created_at DATETIME DEFAULT CURRENT_TIMESTAMP
   );

   INSERT INTO settings (fine_per_day)
   SELECT 5.00
   WHERE NOT EXISTS (SELECT 1 FROM settings);
   ```
3. Confirm these tables are created:
   - `users`
   - `books`
   - `issued_books`
   - `settings`
   - `activity_logs`

## Installation

1. Create and activate virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Update MySQL details in `config.py`:
   - `DB_USER`
   - `DB_PASSWORD`
   - `DB_HOST`
   - `DB_NAME`
   - `DB_PORT`
4. Start application:
   ```bash
   python app.py
   ```
5. Open browser:
   - `http://127.0.0.1:5000`

## Default Admin

On first app start, if there is no admin in the `users` table, the app creates:
- Username: `admin`
- Password: `admin123`
- Email: `admin@library.com`

You can change these in `config.py`:
- `DEFAULT_ADMIN_USERNAME`
- `DEFAULT_ADMIN_PASSWORD`
- `DEFAULT_ADMIN_EMAIL`

## Book Images

- Admin can add/edit book image by:
  - direct image URL (`http/https` only)
  - image file upload (`png`, `jpg`, `jpeg`, `gif`, `webp`)
- Invalid file types (like `.txt`) are rejected by backend validation.
- If image is empty, app shows a default placeholder image.

## File Explanation

- `app.py`: Main Flask app, routes, and helper functions (no blueprints).
- `config.py`: Database and Flask secret configuration.
- `templates/`: Basic HTML pages.
- `static/style.css`: Simple clean styling with responsive media query.
- `static/script.js`: Basic JavaScript confirmations.

## Notes for Beginners

- Keep route logic short and readable.
- Use helper functions (`calculate_fine`, `update_overdue_statuses`) to reduce repeated code.
- Soft delete is used for books/students (`is_active=0`) instead of hard delete.
- Extend later by adding:
  - search filters
  - report export
  - profile pages

## Backup Command

Use this command to take a quick MySQL backup:

```bash
mysqldump -u root -p library_management_db > library_backup.sql
```
