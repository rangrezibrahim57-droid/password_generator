import os
import re
import uuid
import csv
from datetime import date, timedelta
from math import ceil
from io import StringIO
from urllib.parse import urlparse

import mysql.connector
from flask import Flask, render_template, request, redirect, url_for, flash, session, Response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

import config

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["UPLOAD_FOLDER"] = os.path.join("static", "uploads")
app.config["ALLOWED_IMAGE_EXTENSIONS"] = {"png", "jpg", "jpeg", "gif", "webp"}


def get_db_connection():
    """Create and return a MySQL connection."""
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        port=config.DB_PORT,
    )


def get_page_number(page_value):
    """Convert page query value to a safe positive integer."""
    try:
        page = int(page_value)
        return page if page > 0 else 1
    except (TypeError, ValueError):
        return 1


def is_valid_register_number(register_number):
    """Allow letters, numbers, underscore, slash, and hyphen in register number."""
    return bool(re.fullmatch(r"[A-Za-z0-9_/-]{4,30}", register_number))


def is_valid_phone(phone):
    """Allow phone numbers with 10-15 digits and optional leading +."""
    if not phone:
        return True
    return bool(re.fullmatch(r"\+?[0-9]{10,15}", phone))


def get_fine_per_day():
    """Get the current fine-per-day value from the settings table."""
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT fine_per_day FROM settings LIMIT 1")
    setting = cursor.fetchone()
    cursor.close()
    connection.close()
    return float(setting["fine_per_day"]) if setting else 5.00


def get_max_books_per_student():
    """Get max active issued books per student from settings."""
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT max_books_per_student FROM settings LIMIT 1")
    setting = cursor.fetchone()
    cursor.close()
    connection.close()
    return int(setting["max_books_per_student"]) if setting and setting["max_books_per_student"] else 3


def calculate_fine(due_date, returned_date=None):
    """
    Calculate fine using:
    fine = days_late * fine_per_day
    """
    compare_date = returned_date if returned_date else date.today()
    if compare_date <= due_date:
        return 0.0

    days_late = (compare_date - due_date).days
    fine = days_late * get_fine_per_day()
    return round(fine, 2)


def ensure_activity_logs_table():
    """Create activity_logs table for major system actions."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                action TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.commit()
    except mysql.connector.Error as error:
        print(f"Activity logs table setup skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def log_activity(user_id, action_text):
    """Log a major system action in activity_logs table."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO activity_logs (user_id, action) VALUES (%s, %s)",
            (user_id, action_text),
        )
        connection.commit()
    except mysql.connector.Error:
        # Keep app flow simple; no hard failure if log insert fails.
        pass
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def update_overdue_statuses():
    """Mark records as overdue when due date has passed and book is not returned."""
    connection = get_db_connection()
    cursor = connection.cursor()
    cursor.execute(
        """
        UPDATE issued_books
        SET status = 'overdue'
        WHERE returned_date IS NULL AND due_date < CURDATE() AND status = 'issued'
        """
    )
    connection.commit()
    cursor.close()
    connection.close()


def is_logged_in():
    """Check if a user is logged in."""
    return "user_id" in session


def is_admin():
    """Check if current user is admin."""
    return session.get("role") == "admin"


def get_book_image(image_url):
    """Return book image URL or a simple fallback image."""
    if image_url and str(image_url).strip():
        return image_url.strip()
    return "https://dummyimage.com/80x110/e7eef8/1f5fa8&text=Book"


def ensure_upload_folder():
    """Create upload directory if it does not exist."""
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


def is_allowed_image_file(filename):
    """Check whether uploaded file extension is allowed."""
    if "." not in filename:
        return False
    extension = filename.rsplit(".", 1)[1].lower()
    return extension in app.config["ALLOWED_IMAGE_EXTENSIONS"]


def is_valid_image_url(url_text):
    """Validate that URL is http/https and ends with an image extension."""
    if not url_text:
        return False
    url_text = url_text.strip()
    try:
        parsed = urlparse(url_text)
    except ValueError:
        return False

    if parsed.scheme not in ["http", "https"] or not parsed.netloc:
        return False

    path = parsed.path.lower()
    return any(path.endswith(f".{ext}") for ext in app.config["ALLOWED_IMAGE_EXTENSIONS"])


def save_uploaded_image(file_storage):
    """Save uploaded image to static/uploads and return public URL path."""
    if not file_storage or not file_storage.filename:
        return None

    if not is_allowed_image_file(file_storage.filename):
        return None

    content_type = str(file_storage.content_type).lower()
    if not content_type.startswith("image/"):
        return None

    original_name = secure_filename(file_storage.filename)
    extension = original_name.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{extension}"
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
    file_storage.save(file_path)
    return f"/static/uploads/{unique_name}"


def ensure_books_image_column():
    """Add image_url column to books table if it does not exist."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT COUNT(*) AS column_count
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = 'books'
              AND COLUMN_NAME = 'image_url'
            """
            ,
            (config.DB_NAME,),
        )
        exists = cursor.fetchone()["column_count"] > 0

        if not exists:
            alter_cursor = connection.cursor()
            alter_cursor.execute("ALTER TABLE books ADD COLUMN image_url VARCHAR(500) NULL")
            connection.commit()
            alter_cursor.close()
    except mysql.connector.Error as error:
        print(f"Books table update skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def ensure_books_description_column():
    """Add description column to books table if it does not exist."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT COUNT(*) AS column_count
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = 'books'
              AND COLUMN_NAME = 'description'
            """,
            (config.DB_NAME,),
        )
        exists = cursor.fetchone()["column_count"] > 0

        if not exists:
            alter_cursor = connection.cursor()
            alter_cursor.execute("ALTER TABLE books ADD COLUMN description TEXT NULL")
            connection.commit()
            alter_cursor.close()
    except mysql.connector.Error as error:
        print(f"Books description update skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def ensure_books_category_column():
    """Add category column to books table if it does not exist."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT COUNT(*) AS column_count
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = 'books'
              AND COLUMN_NAME = 'category'
            """,
            (config.DB_NAME,),
        )
        exists = cursor.fetchone()["column_count"] > 0

        if not exists:
            alter_cursor = connection.cursor()
            alter_cursor.execute("ALTER TABLE books ADD COLUMN category VARCHAR(100) NULL")
            connection.commit()
            alter_cursor.close()
    except mysql.connector.Error as error:
        print(f"Books category update skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def ensure_soft_delete_columns():
    """Add is_active soft-delete flag to users and books."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        items = [
            ("users", "is_active", "ALTER TABLE users ADD COLUMN is_active TINYINT(1) NOT NULL DEFAULT 1"),
            ("books", "is_active", "ALTER TABLE books ADD COLUMN is_active TINYINT(1) NOT NULL DEFAULT 1"),
        ]

        for table_name, column_name, alter_sql in items:
            cursor.execute(
                """
                SELECT COUNT(*) AS column_count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s
                  AND TABLE_NAME = %s
                  AND COLUMN_NAME = %s
                """,
                (config.DB_NAME, table_name, column_name),
            )
            exists = cursor.fetchone()["column_count"] > 0
            if not exists:
                alter_cursor = connection.cursor()
                alter_cursor.execute(alter_sql)
                connection.commit()
                alter_cursor.close()
    except mysql.connector.Error as error:
        print(f"Soft delete columns update skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def ensure_settings_max_books_column():
    """Add max_books_per_student to settings table if missing."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT COUNT(*) AS column_count
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = 'settings'
              AND COLUMN_NAME = 'max_books_per_student'
            """,
            (config.DB_NAME,),
        )
        exists = cursor.fetchone()["column_count"] > 0

        if not exists:
            alter_cursor = connection.cursor()
            alter_cursor.execute("ALTER TABLE settings ADD COLUMN max_books_per_student INT NOT NULL DEFAULT 3")
            connection.commit()
            alter_cursor.close()
    except mysql.connector.Error as error:
        print(f"Settings max books column update skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def ensure_user_profile_columns():
    """Add student profile columns to users table if they do not exist."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        required_columns = [
            ("full_name", "ALTER TABLE users ADD COLUMN full_name VARCHAR(150) NULL"),
            ("register_number", "ALTER TABLE users ADD COLUMN register_number VARCHAR(50) NULL"),
            ("course", "ALTER TABLE users ADD COLUMN course VARCHAR(120) NULL"),
            ("class_name", "ALTER TABLE users ADD COLUMN class_name VARCHAR(80) NULL"),
            ("year_semester", "ALTER TABLE users ADD COLUMN year_semester VARCHAR(50) NULL"),
            ("phone", "ALTER TABLE users ADD COLUMN phone VARCHAR(20) NULL"),
        ]

        for column_name, alter_sql in required_columns:
            cursor.execute(
                """
                SELECT COUNT(*) AS column_count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s
                  AND TABLE_NAME = 'users'
                  AND COLUMN_NAME = %s
                """,
                (config.DB_NAME, column_name),
            )
            exists = cursor.fetchone()["column_count"] > 0
            if not exists:
                alter_cursor = connection.cursor()
                alter_cursor.execute(alter_sql)
                connection.commit()
                alter_cursor.close()

        # Make register_number unique (if not already indexed).
        cursor.execute(
            """
            SELECT COUNT(*) AS index_count
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = 'users'
              AND INDEX_NAME = 'uq_users_register_number'
            """,
            (config.DB_NAME,),
        )
        has_index = cursor.fetchone()["index_count"] > 0
        if not has_index:
            index_cursor = connection.cursor()
            index_cursor.execute(
                """
                CREATE UNIQUE INDEX uq_users_register_number
                ON users (register_number)
                """
            )
            connection.commit()
            index_cursor.close()
    except mysql.connector.Error as error:
        print(f"Users table profile update skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def ensure_default_admin():
    """
    Create a default admin user only when no admin exists.
    This keeps first-time setup easy for beginners.
    """
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1")
        admin_user = cursor.fetchone()

        if admin_user:
            return

        insert_cursor = connection.cursor()
        insert_cursor.execute(
            """
            INSERT INTO users (username, email, password_hash, role)
            VALUES (%s, %s, %s, 'admin')
            """,
            (
                config.DEFAULT_ADMIN_USERNAME,
                config.DEFAULT_ADMIN_EMAIL,
                generate_password_hash(config.DEFAULT_ADMIN_PASSWORD),
            ),
        )
        connection.commit()
        insert_cursor.close()
        print("Default admin created: username='admin', password='admin123'")
    except mysql.connector.Error as error:
        print(f"Default admin setup skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def seed_sample_data():
    """
    Insert beginner-friendly sample data:
    - at least 10 student users
    - at least 20 books
    - up to 10 issued book records
    """
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Ensure minimum 10 students
        cursor.execute("SELECT COUNT(*) AS total_students FROM users WHERE role = 'student' AND is_active = 1")
        total_students = cursor.fetchone()["total_students"]
        if total_students < 10:
            sample_students = [
                ("Arjun Menon", "REG2026CS001", "BSc Computer Science", "CS-A", "Semester 4", "9876500001"),
                ("Meera Nair", "REG2026CS002", "BSc Computer Science", "CS-A", "Semester 4", "9876500002"),
                ("Rahul Verma", "REG2026CS003", "BSc Computer Science", "CS-B", "Semester 4", "9876500003"),
                ("Ananya Das", "REG2026CS004", "BSc Computer Science", "CS-B", "Semester 4", "9876500004"),
                ("Karthik Iyer", "REG2026IT005", "BTech Information Technology", "IT-A", "Semester 6", "9876500005"),
                ("Sneha Reddy", "REG2026IT006", "BTech Information Technology", "IT-A", "Semester 6", "9876500006"),
                ("Naveen Kumar", "REG2026EC007", "BTech Electronics", "EC-A", "Semester 6", "9876500007"),
                ("Priya Sharma", "REG2026EC008", "BTech Electronics", "EC-B", "Semester 6", "9876500008"),
                ("Vikram Patel", "REG2026ME009", "BTech Mechanical", "ME-A", "Semester 6", "9876500009"),
                ("Aisha Khan", "REG2026BA010", "BBA", "BBA-A", "Semester 4", "9876500010"),
            ]
            insert_cursor = connection.cursor()
            for full_name, register_number, course, class_name, year_semester, phone in sample_students:
                username = register_number.lower()
                email = f"{register_number.lower()}@college.com"
                insert_cursor.execute(
                    """
                    INSERT IGNORE INTO users
                    (username, email, password_hash, role, full_name, register_number, course, class_name, year_semester, phone)
                    VALUES (%s, %s, %s, 'student', %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        username,
                        email,
                        generate_password_hash("student123"),
                        full_name,
                        register_number,
                        course,
                        class_name,
                        year_semester,
                        phone,
                    ),
                )
            connection.commit()
            insert_cursor.close()

        # Ensure minimum 20 books
        cursor.execute("SELECT COUNT(*) AS total_books FROM books WHERE is_active = 1")
        total_books = cursor.fetchone()["total_books"]
        if total_books < 20:
            sample_books = [
                ("Introduction to Python", "A. Sharma", "ISBN-10001", "Beginner guide to Python programming and problem solving."),
                ("Database Fundamentals", "P. Rao", "ISBN-10002", "Covers database design, SQL queries, and normalization."),
                ("Flask Web Basics", "M. Khan", "ISBN-10003", "Hands-on introduction to Flask web application development."),
                ("Computer Networks", "R. Das", "ISBN-10004", "Networking models, protocols, and practical communication concepts."),
                ("Operating Systems", "T. Kumar", "ISBN-10005", "Processes, memory, file systems, and OS scheduling basics."),
                ("Data Structures", "N. Singh", "ISBN-10006", "Arrays, linked lists, stacks, queues, trees, and hashing."),
                ("Algorithms Made Easy", "K. Verma", "ISBN-10007", "Sorting, searching, recursion, and dynamic programming."),
                ("Software Engineering", "S. Iyer", "ISBN-10008", "Software lifecycle, requirements, testing, and maintenance."),
                ("Web Development 101", "L. Patel", "ISBN-10009", "HTML, CSS, JavaScript basics for beginner web developers."),
                ("C Programming", "D. Mehta", "ISBN-10010", "Core C language syntax, pointers, and structured programming."),
                ("Java for Beginners", "A. Joseph", "ISBN-10011", "Object-oriented programming using Java fundamentals."),
                ("Machine Learning Intro", "H. Ali", "ISBN-10012", "Basics of ML models, training, and evaluation workflows."),
                ("Artificial Intelligence", "R. Gupta", "ISBN-10013", "AI concepts, agents, reasoning, and simple applications."),
                ("Cloud Computing", "V. Reddy", "ISBN-10014", "Cloud models, services, deployment options, and security."),
                ("Cyber Security Basics", "I. Thomas", "ISBN-10015", "Threats, vulnerabilities, and practical security controls."),
                ("Project Management", "P. Sen", "ISBN-10016", "Planning, scheduling, risk management, and teamwork."),
                ("Statistics for CS", "G. Roy", "ISBN-10017", "Probability, distributions, and statistics for computing."),
                ("Discrete Mathematics", "M. Bose", "ISBN-10018", "Logic, sets, graphs, and combinatorics for CS students."),
                ("Computer Architecture", "J. Nair", "ISBN-10019", "CPU design, memory hierarchy, and instruction pipelines."),
                ("Technical Communication", "B. George", "ISBN-10020", "Professional writing, reports, and presentation skills."),
            ]
            insert_cursor = connection.cursor()
            for title, author, isbn, description in sample_books:
                insert_cursor.execute(
                    """
                    INSERT IGNORE INTO books (title, author, isbn, quantity, image_url, description)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (title, author, isbn, 5, "", description),
                )
            connection.commit()
            insert_cursor.close()

        # Ensure up to 10 issued records for demo
        cursor.execute("SELECT COUNT(*) AS total_issued FROM issued_books")
        total_issued = cursor.fetchone()["total_issued"]
        if total_issued < 10:
            needed_issued = 10 - total_issued
            cursor.execute("SELECT id FROM users WHERE role = 'student' ORDER BY id ASC LIMIT 10")
            student_ids = [row["id"] for row in cursor.fetchall()]

            cursor.execute("SELECT id FROM books ORDER BY id ASC LIMIT 10")
            book_ids = [row["id"] for row in cursor.fetchall()]

            fine_per_day = get_fine_per_day()
            insert_cursor = connection.cursor()
            max_rows = min(len(student_ids), len(book_ids), needed_issued)
            for i in range(max_rows):
                student_id = student_ids[i]
                book_id = book_ids[i]

                issue_date = date.today() - timedelta(days=15 + i)
                due_date = issue_date + timedelta(days=10)

                if i < 4:
                    # Active issued
                    status = "issued"
                    returned_date = None
                    fine_amount = 0.0
                    is_paid = 0
                    insert_cursor.execute(
                        """
                        INSERT INTO issued_books
                        (student_id, book_id, issue_date, due_date, returned_date, status, fine_amount, is_paid)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (student_id, book_id, issue_date, due_date, returned_date, status, fine_amount, is_paid),
                    )
                    # Decrease stock for active issued books.
                    insert_cursor.execute("UPDATE books SET quantity = quantity - 1 WHERE id = %s AND quantity > 0", (book_id,))
                elif i < 7:
                    # Returned on time
                    returned_date = due_date - timedelta(days=1)
                    insert_cursor.execute(
                        """
                        INSERT INTO issued_books
                        (student_id, book_id, issue_date, due_date, returned_date, status, fine_amount, is_paid)
                        VALUES (%s, %s, %s, %s, %s, 'returned', 0.00, 1)
                        """,
                        (student_id, book_id, issue_date, due_date, returned_date),
                    )
                else:
                    # Returned late with fine paid.
                    returned_date = due_date + timedelta(days=3)
                    fine_amount = round(3 * fine_per_day, 2)
                    insert_cursor.execute(
                        """
                        INSERT INTO issued_books
                        (student_id, book_id, issue_date, due_date, returned_date, status, fine_amount, is_paid)
                        VALUES (%s, %s, %s, %s, %s, 'overdue', %s, 1)
                        """,
                        (student_id, book_id, issue_date, due_date, returned_date, fine_amount),
                    )

            connection.commit()
            insert_cursor.close()

    except mysql.connector.Error as error:
        print(f"Sample data seeding skipped: {error}")
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@app.context_processor
def inject_user_data():
    """Make session data available in templates."""
    return {
        "current_user_id": session.get("user_id"),
        "current_username": session.get("username"),
        "current_full_name": session.get("full_name"),
        "current_display_name": session.get("full_name") or session.get("username"),
        "current_role": session.get("role"),
        "default_book_image": get_book_image(""),
    }


# Route: Home redirect based on login state and role.
@app.route("/")
def home():
    if not is_logged_in():
        return render_template("index.html")

    if is_admin():
        return redirect(url_for("dashboard"))
    return redirect(url_for("my_books"))


# Route: Self-registration disabled. Admins create student accounts.
@app.route("/register", methods=["GET", "POST"])
def register():
    flash("Self-registration is disabled. Please contact the library admin.", "error")
    return redirect(url_for("login"))


# Route: Login user and start session.
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username = %s AND is_active = 1", (username,))
        user = cursor.fetchone()
        cursor.close()
        connection.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user.get("full_name")
            session["role"] = user["role"]
            flash("Login successful.", "success")
            return redirect(url_for("home"))

        flash("Invalid username or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


# Route: Logout user and clear session.
@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("login"))


# Route: Admin dashboard with system summary cards.
@app.route("/dashboard")
def dashboard():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    update_overdue_statuses()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total_books FROM books WHERE is_active = 1")
    total_books = cursor.fetchone()["total_books"]

    cursor.execute("SELECT COUNT(*) AS total_students FROM users WHERE role = 'student' AND is_active = 1")
    total_students = cursor.fetchone()["total_students"]

    cursor.execute("SELECT COUNT(*) AS books_issued FROM issued_books WHERE returned_date IS NULL")
    books_issued = cursor.fetchone()["books_issued"]

    cursor.execute("SELECT COUNT(*) AS overdue_books FROM issued_books WHERE returned_date IS NULL AND due_date < CURDATE()")
    overdue_books = cursor.fetchone()["overdue_books"]

    cursor.execute("SELECT IFNULL(SUM(fine_amount), 0) AS fine_collected FROM issued_books WHERE is_paid = 1")
    fine_collected = float(cursor.fetchone()["fine_collected"])

    cursor.execute(
        """
        SELECT COUNT(*) AS due_soon_count
        FROM issued_books
        WHERE returned_date IS NULL
          AND due_date >= CURDATE()
          AND due_date <= DATE_ADD(CURDATE(), INTERVAL 2 DAY)
        """
    )
    due_soon_count = cursor.fetchone()["due_soon_count"]

    student_page = get_page_number(request.args.get("student_page", 1))
    student_per_page = 10
    student_offset = (student_page - 1) * student_per_page
    student_total_pages = ceil(total_students / student_per_page) if total_students > 0 else 1

    cursor.execute(
        """
        SELECT u.id,
               u.full_name,
               u.register_number,
               u.course,
               u.class_name,
               u.email,
               u.phone,
               IFNULL(SUM(ib.fine_amount), 0) AS total_fine
        FROM users u
        LEFT JOIN issued_books ib ON ib.student_id = u.id
        WHERE u.role = 'student' AND u.is_active = 1
        GROUP BY u.id, u.full_name, u.register_number, u.course, u.class_name, u.email, u.phone
        ORDER BY u.full_name, u.username
        LIMIT %s OFFSET %s
        """,
        (student_per_page, student_offset),
    )
    student_profiles = cursor.fetchall()

    cursor.execute(
        """
        SELECT DATE_FORMAT(issue_date, '%%Y-%%m') AS issue_month, COUNT(*) AS total_issued
        FROM issued_books
        GROUP BY DATE_FORMAT(issue_date, '%%Y-%%m')
        ORDER BY issue_month DESC
        LIMIT 6
        """
    )
    monthly_rows = cursor.fetchall()
    monthly_rows.reverse()
    monthly_max = max([row["total_issued"] for row in monthly_rows], default=1)
    monthly_issued = []
    for row in monthly_rows:
        bar_width = int((row["total_issued"] / monthly_max) * 100) if monthly_max > 0 else 0
        monthly_issued.append(
            {
                "month": row["issue_month"],
                "count": row["total_issued"],
                "width": bar_width,
            }
        )

    cursor.close()
    connection.close()

    return render_template(
        "dashboard.html",
        total_books=total_books,
        total_students=total_students,
        books_issued=books_issued,
        overdue_books=overdue_books,
        fine_collected=fine_collected,
        due_soon_count=due_soon_count,
        student_profiles=student_profiles,
        student_page=student_page,
        student_total_pages=student_total_pages,
        monthly_issued=monthly_issued,
    )


# Route: Admin system settings (fine per day and max books per student).
@app.route("/settings", methods=["GET", "POST"])
def settings():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":
        fine_per_day = request.form.get("fine_per_day", "").strip()
        max_books_per_student = request.form.get("max_books_per_student", "").strip()

        try:
            fine_value = float(fine_per_day)
            max_value = int(max_books_per_student)
            if fine_value < 0 or max_value <= 0:
                raise ValueError
        except ValueError:
            cursor.close()
            connection.close()
            flash("Enter valid numeric settings values.", "error")
            return redirect(url_for("settings"))

        update_cursor = connection.cursor()
        update_cursor.execute("SELECT COUNT(*) FROM settings")
        settings_count = update_cursor.fetchone()[0]
        if settings_count == 0:
            update_cursor.execute(
                "INSERT INTO settings (fine_per_day, max_books_per_student) VALUES (%s, %s)",
                (fine_value, max_value),
            )
        else:
            update_cursor.execute(
                "UPDATE settings SET fine_per_day = %s, max_books_per_student = %s LIMIT 1",
                (fine_value, max_value),
            )
        connection.commit()
        update_cursor.close()
        log_activity(session["user_id"], f"Settings updated: fine_per_day={fine_value}, max_books_per_student={max_value}")
        flash("Settings updated successfully.", "success")

    cursor.execute("SELECT * FROM settings LIMIT 1")
    setting = cursor.fetchone()
    cursor.close()
    connection.close()
    return render_template("settings.html", setting=setting)


# Route: Admin activity logs list.
@app.route("/activity-logs")
def activity_logs():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    page = get_page_number(request.args.get("page", 1))
    per_page = 10
    offset = (page - 1) * per_page
    search = request.args.get("search", "").strip()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if search:
        cursor.execute("SELECT COUNT(*) AS total FROM activity_logs WHERE action LIKE %s", (f"%{search}%",))
    else:
        cursor.execute("SELECT COUNT(*) AS total FROM activity_logs")
    total_count = cursor.fetchone()["total"]
    total_pages = ceil(total_count / per_page) if total_count > 0 else 1

    if search:
        cursor.execute(
            """
            SELECT al.id, al.user_id, u.username, al.action, al.created_at
            FROM activity_logs al
            LEFT JOIN users u ON u.id = al.user_id
            WHERE al.action LIKE %s
            ORDER BY al.id DESC
            LIMIT %s OFFSET %s
            """,
            (f"%{search}%", per_page, offset),
        )
    else:
        cursor.execute(
            """
            SELECT al.id, al.user_id, u.username, al.action, al.created_at
            FROM activity_logs al
            LEFT JOIN users u ON u.id = al.user_id
            ORDER BY al.id DESC
            LIMIT %s OFFSET %s
            """,
            (per_page, offset),
        )
    logs = cursor.fetchall()
    cursor.close()
    connection.close()

    return render_template("activity_logs.html", logs=logs, page=page, total_pages=total_pages, search=search)


def build_csv_response(filename, headers, rows):
    """Build a downloadable CSV response."""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    csv_content = output.getvalue()
    output.close()
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# Route: Export students list to CSV.
@app.route("/export/students")
def export_students():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT full_name, register_number, course, class_name, year_semester, phone, email, username
        FROM users
        WHERE role = 'student' AND is_active = 1
        ORDER BY full_name
        """
    )
    rows = cursor.fetchall()
    cursor.close()
    connection.close()

    data_rows = [
        [
            row["full_name"],
            row["register_number"],
            row["course"],
            row["class_name"],
            row["year_semester"],
            row["phone"],
            row["email"],
            row["username"],
        ]
        for row in rows
    ]
    return build_csv_response(
        "students_export.csv",
        ["Full Name", "Register Number", "Course", "Class", "Year/Semester", "Phone", "Email", "Username"],
        data_rows,
    )


# Route: Export issued records to CSV.
@app.route("/export/issued")
def export_issued():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT u.full_name, u.register_number, b.title, ib.issue_date, ib.due_date, ib.returned_date, ib.status, ib.fine_amount, ib.is_paid
        FROM issued_books ib
        JOIN users u ON u.id = ib.student_id
        JOIN books b ON b.id = ib.book_id
        ORDER BY ib.id DESC
        """
    )
    rows = cursor.fetchall()
    cursor.close()
    connection.close()

    data_rows = [
        [
            row["full_name"],
            row["register_number"],
            row["title"],
            row["issue_date"],
            row["due_date"],
            row["returned_date"],
            row["status"],
            row["fine_amount"],
            "Yes" if row["is_paid"] == 1 else "No",
        ]
        for row in rows
    ]
    return build_csv_response(
        "issued_records_export.csv",
        ["Student", "Register Number", "Book", "Issue Date", "Due Date", "Returned Date", "Status", "Fine", "Fine Paid"],
        data_rows,
    )


# Route: Export fine history to CSV.
@app.route("/export/fine-history")
def export_fine_history():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT u.full_name, u.register_number, b.title, ib.fine_amount, ib.is_paid, ib.returned_date
        FROM issued_books ib
        JOIN users u ON u.id = ib.student_id
        JOIN books b ON b.id = ib.book_id
        WHERE ib.fine_amount > 0
        ORDER BY ib.id DESC
        """
    )
    rows = cursor.fetchall()
    cursor.close()
    connection.close()

    data_rows = [
        [
            row["full_name"],
            row["register_number"],
            row["title"],
            row["fine_amount"],
            "Yes" if row["is_paid"] == 1 else "No",
            row["returned_date"],
        ]
        for row in rows
    ]
    return build_csv_response(
        "fine_history_export.csv",
        ["Student", "Register Number", "Book", "Fine Amount", "Fine Paid", "Returned Date"],
        data_rows,
    )


# Route: Add and list books.
@app.route("/books", methods=["GET", "POST"])
def books():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        quantity = request.form.get("quantity", "0").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        image_url_input = request.form.get("image_url", "").strip()
        image_file = request.files.get("image_file")

        if not title or not author or not isbn or not quantity.isdigit():
            flash("Please enter valid book details.", "error")
            return redirect(url_for("books"))

        uploaded_image_path = save_uploaded_image(image_file)
        if image_file and image_file.filename and not uploaded_image_path:
            flash("Invalid file. Upload only image files (png, jpg, jpeg, gif, webp).", "error")
            return redirect(url_for("books"))

        if image_url_input and not is_valid_image_url(image_url_input):
            flash("Invalid image URL. Use a valid http/https direct image link.", "error")
            return redirect(url_for("books"))

        image_url = uploaded_image_path if uploaded_image_path else image_url_input

        connection = get_db_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO books (title, author, isbn, quantity, image_url, description, category)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    title,
                    author,
                    isbn,
                    int(quantity),
                    image_url,
                    description,
                    category if category else None,
                ),
            )
            connection.commit()
            log_activity(session["user_id"], f"Book added: {title}")
            flash("Book added successfully.", "success")
        except mysql.connector.Error:
            flash("ISBN must be unique.", "error")
        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("books"))

    page = get_page_number(request.args.get("page", 1))
    category_filter = request.args.get("category", "").strip()
    per_page = 10
    offset = (page - 1) * per_page

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    count_sql = "SELECT COUNT(*) AS total_books FROM books WHERE is_active = 1"
    count_params = []
    if category_filter:
        count_sql += " AND category = %s"
        count_params.append(category_filter)
    cursor.execute(count_sql, tuple(count_params))
    total_books_count = cursor.fetchone()["total_books"]
    total_pages = ceil(total_books_count / per_page) if total_books_count > 0 else 1

    list_sql = "SELECT * FROM books WHERE is_active = 1"
    list_params = []
    if category_filter:
        list_sql += " AND category = %s"
        list_params.append(category_filter)
    list_sql += " ORDER BY id DESC LIMIT %s OFFSET %s"
    list_params.extend([per_page, offset])
    cursor.execute(list_sql, tuple(list_params))
    all_books = cursor.fetchall()

    cursor.execute(
        """
        SELECT DISTINCT category
        FROM books
        WHERE is_active = 1 AND category IS NOT NULL AND category <> ''
        ORDER BY category
        """
    )
    categories = [row["category"] for row in cursor.fetchall()]
    cursor.close()
    connection.close()
    return render_template(
        "books.html",
        books=all_books,
        edit_book=None,
        page=page,
        total_pages=total_pages,
        categories=categories,
        category_filter=category_filter,
    )


# Route: Edit selected book.
@app.route("/books/edit/<int:book_id>", methods=["GET", "POST"])
def edit_book(book_id):
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        quantity = request.form.get("quantity", "0").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        image_url_input = request.form.get("image_url", "").strip()
        image_file = request.files.get("image_file")

        if not title or not author or not isbn or not quantity.isdigit():
            flash("Please enter valid details.", "error")
            cursor.close()
            connection.close()
            return redirect(url_for("edit_book", book_id=book_id))

        try:
            uploaded_image_path = save_uploaded_image(image_file)
            if image_file and image_file.filename and not uploaded_image_path:
                flash("Invalid file. Upload only image files (png, jpg, jpeg, gif, webp).", "error")
                cursor.close()
                connection.close()
                return redirect(url_for("edit_book", book_id=book_id))

            if image_url_input and not is_valid_image_url(image_url_input):
                flash("Invalid image URL. Use a valid http/https direct image link.", "error")
                cursor.close()
                connection.close()
                return redirect(url_for("edit_book", book_id=book_id))

            cursor.execute("SELECT image_url FROM books WHERE id = %s", (book_id,))
            existing_book = cursor.fetchone()
            existing_image_url = existing_book["image_url"] if existing_book else ""
            image_url = uploaded_image_path if uploaded_image_path else image_url_input
            if not image_url:
                image_url = existing_image_url

            update_cursor = connection.cursor()
            update_cursor.execute(
                """
                UPDATE books
                SET title = %s, author = %s, isbn = %s, quantity = %s, image_url = %s, description = %s, category = %s
                WHERE id = %s
                """,
                (
                    title,
                    author,
                    isbn,
                    int(quantity),
                    image_url,
                    description,
                    category if category else None,
                    book_id,
                ),
            )
            connection.commit()
            update_cursor.close()
            log_activity(session["user_id"], f"Book updated: {title}")
            flash("Book updated successfully.", "success")
            cursor.close()
            connection.close()
            return redirect(url_for("books"))
        except mysql.connector.Error:
            flash("Could not update book. Check ISBN uniqueness.", "error")

    cursor.execute("SELECT * FROM books WHERE id = %s AND is_active = 1", (book_id,))
    selected_book = cursor.fetchone()

    page = get_page_number(request.args.get("page", 1))
    per_page = 10
    offset = (page - 1) * per_page

    category_filter = request.args.get("category", "").strip()
    cursor.execute(
        "SELECT COUNT(*) AS total_books FROM books WHERE is_active = 1"
        + (" AND category = %s" if category_filter else ""),
        (category_filter,) if category_filter else (),
    )
    total_books_count = cursor.fetchone()["total_books"]
    total_pages = ceil(total_books_count / per_page) if total_books_count > 0 else 1

    list_sql = "SELECT * FROM books WHERE is_active = 1"
    list_params = []
    if category_filter:
        list_sql += " AND category = %s"
        list_params.append(category_filter)
    list_sql += " ORDER BY id DESC LIMIT %s OFFSET %s"
    list_params.extend([per_page, offset])
    cursor.execute(list_sql, tuple(list_params))
    all_books = cursor.fetchall()

    cursor.execute(
        """
        SELECT DISTINCT category
        FROM books
        WHERE is_active = 1 AND category IS NOT NULL AND category <> ''
        ORDER BY category
        """
    )
    categories = [row["category"] for row in cursor.fetchall()]

    cursor.close()
    connection.close()

    if not selected_book:
        flash("Book not found.", "error")
        return redirect(url_for("books"))

    return render_template(
        "books.html",
        books=all_books,
        edit_book=selected_book,
        page=page,
        total_pages=total_pages,
        categories=categories,
        category_filter=category_filter,
    )


# Route: Delete selected book.
@app.route("/books/delete/<int:book_id>", methods=["POST"])
def delete_book(book_id):
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT COUNT(*) AS active_count
        FROM issued_books
        WHERE book_id = %s AND returned_date IS NULL
        """,
        (book_id,),
    )
    active_count = cursor.fetchone()["active_count"]
    if active_count > 0:
        cursor.close()
        connection.close()
        flash("Cannot deactivate book because it is currently issued.", "error")
        return redirect(url_for("books"))

    update_cursor = connection.cursor()
    update_cursor.execute("UPDATE books SET is_active = 0 WHERE id = %s", (book_id,))
    connection.commit()
    update_cursor.close()
    cursor.close()
    connection.close()

    log_activity(session["user_id"], f"Book deactivated: id={book_id}")
    flash("Book deleted successfully.", "success")
    return redirect(url_for("books"))


# Route: Add and list students.
@app.route("/students", methods=["GET", "POST"])
def students():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        full_name = request.form.get("full_name", "").strip()
        register_number = request.form.get("register_number", "").strip()
        course = request.form.get("course", "").strip()
        class_name = request.form.get("class_name", "").strip()
        year_semester = request.form.get("year_semester", "").strip()
        phone = request.form.get("phone", "").strip()

        if not username or not email or not password or not full_name or not register_number or not course or not class_name:
            flash("All student fields are required.", "error")
            return redirect(url_for("students"))
        if not is_valid_register_number(register_number):
            flash("Register number format is invalid.", "error")
            return redirect(url_for("students"))
        if not is_valid_phone(phone):
            flash("Phone format is invalid. Use 10-15 digits.", "error")
            return redirect(url_for("students"))

        password_hash = generate_password_hash(password)

        connection = None
        cursor = None
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
            cursor.execute(
                """
                INSERT INTO users
                (username, email, password_hash, role, full_name, register_number, course, class_name, year_semester, phone)
                VALUES (%s, %s, %s, 'student', %s, %s, %s, %s, %s, %s)
                """,
                (username, email, password_hash, full_name, register_number, course, class_name, year_semester, phone),
            )
            connection.commit()
            log_activity(session["user_id"], f"Student added: {full_name} ({register_number})")
            flash("Student added successfully.", "success")
        except mysql.connector.Error:
            flash("Username, email, or register number already exists.", "error")
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

        return redirect(url_for("students"))

    page = get_page_number(request.args.get("page", 1))
    per_page = 10
    offset = (page - 1) * per_page

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS total_students FROM users WHERE role = 'student' AND is_active = 1")
    total_students_count = cursor.fetchone()["total_students"]
    total_pages = ceil(total_students_count / per_page) if total_students_count > 0 else 1

    cursor.execute(
        """
        SELECT id, full_name, register_number, course, class_name, year_semester, phone, username, email, created_at
        FROM users
        WHERE role = 'student' AND is_active = 1
        ORDER BY id DESC
        LIMIT %s OFFSET %s
        """,
        (per_page, offset),
    )
    all_students = cursor.fetchall()
    cursor.close()
    connection.close()

    return render_template(
        "students.html",
        students=all_students,
        edit_student=None,
        page=page,
        total_pages=total_pages,
    )


# Route: Edit selected student.
@app.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
def edit_student(student_id):
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        register_number = request.form.get("register_number", "").strip()
        course = request.form.get("course", "").strip()
        class_name = request.form.get("class_name", "").strip()
        year_semester = request.form.get("year_semester", "").strip()
        phone = request.form.get("phone", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not full_name or not register_number or not course or not class_name or not username or not email:
            flash("Please fill all required student fields.", "error")
            cursor.close()
            connection.close()
            return redirect(url_for("edit_student", student_id=student_id))
        if not is_valid_register_number(register_number):
            flash("Register number format is invalid.", "error")
            cursor.close()
            connection.close()
            return redirect(url_for("edit_student", student_id=student_id))
        if not is_valid_phone(phone):
            flash("Phone format is invalid. Use 10-15 digits.", "error")
            cursor.close()
            connection.close()
            return redirect(url_for("edit_student", student_id=student_id))

        try:
            update_cursor = connection.cursor()
            if password:
                password_hash = generate_password_hash(password)
                update_cursor.execute(
                    """
                    UPDATE users
                    SET full_name = %s,
                        register_number = %s,
                        course = %s,
                        class_name = %s,
                        year_semester = %s,
                        phone = %s,
                        username = %s,
                        email = %s,
                        password_hash = %s
                    WHERE id = %s AND role = 'student'
                    """,
                    (
                        full_name,
                        register_number,
                        course,
                        class_name,
                        year_semester,
                        phone,
                        username,
                        email,
                        password_hash,
                        student_id,
                    ),
                )
            else:
                update_cursor.execute(
                    """
                    UPDATE users
                    SET full_name = %s,
                        register_number = %s,
                        course = %s,
                        class_name = %s,
                        year_semester = %s,
                        phone = %s,
                        username = %s,
                        email = %s
                    WHERE id = %s AND role = 'student'
                    """,
                    (
                        full_name,
                        register_number,
                        course,
                        class_name,
                        year_semester,
                        phone,
                        username,
                        email,
                        student_id,
                    ),
                )
            connection.commit()
            update_cursor.close()
            log_activity(session["user_id"], f"Student updated: {full_name} ({register_number})")
            flash("Student updated successfully.", "success")
            cursor.close()
            connection.close()
            return redirect(url_for("students"))
        except mysql.connector.Error:
            flash("Could not update student. Username, email, or register number may already exist.", "error")

    cursor.execute(
        """
        SELECT id, full_name, register_number, course, class_name, year_semester, phone, username, email
        FROM users
        WHERE id = %s AND role = 'student' AND is_active = 1
        """,
        (student_id,),
    )
    selected_student = cursor.fetchone()

    page = get_page_number(request.args.get("page", 1))
    per_page = 10
    offset = (page - 1) * per_page

    cursor.execute("SELECT COUNT(*) AS total_students FROM users WHERE role = 'student' AND is_active = 1")
    total_students_count = cursor.fetchone()["total_students"]
    total_pages = ceil(total_students_count / per_page) if total_students_count > 0 else 1

    cursor.execute(
        """
        SELECT id, full_name, register_number, course, class_name, year_semester, phone, username, email, created_at
        FROM users
        WHERE role = 'student' AND is_active = 1
        ORDER BY id DESC
        LIMIT %s OFFSET %s
        """,
        (per_page, offset),
    )
    all_students = cursor.fetchall()

    cursor.close()
    connection.close()

    if not selected_student:
        flash("Student not found.", "error")
        return redirect(url_for("students"))

    return render_template(
        "students.html",
        students=all_students,
        edit_student=selected_student,
        page=page,
        total_pages=total_pages,
    )


# Route: Delete selected student.
@app.route("/students/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT COUNT(*) AS active_count
        FROM issued_books
        WHERE student_id = %s AND returned_date IS NULL
        """,
        (student_id,),
    )
    active_count = cursor.fetchone()["active_count"]
    if active_count > 0:
        cursor.close()
        connection.close()
        flash("Cannot deactivate student with active issued books.", "error")
        return redirect(url_for("students"))

    update_cursor = connection.cursor()
    update_cursor.execute("UPDATE users SET is_active = 0 WHERE id = %s AND role = 'student'", (student_id,))
    connection.commit()
    update_cursor.close()
    cursor.close()
    connection.close()

    log_activity(session["user_id"], f"Student deactivated: id={student_id}")
    flash("Student deleted successfully.", "success")
    return redirect(url_for("students"))


# Route: Issue books, return books, and manage overdue/fine records.
@app.route("/issue", methods=["GET", "POST"])
def issue():
    if not is_logged_in() or not is_admin():
        flash("Admin access required.", "error")
        return redirect(url_for("login"))

    update_overdue_statuses()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "issue":
            student_id = request.form.get("student_id", "").strip()
            book_id = request.form.get("book_id", "").strip()
            days = request.form.get("days", "14").strip()

            if not student_id.isdigit() or not book_id.isdigit() or not days.isdigit():
                flash("Invalid issue details.", "error")
                return redirect(url_for("issue"))

            student_id = int(student_id)
            book_id = int(book_id)
            days = int(days)

            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT IFNULL(SUM(fine_amount), 0) AS unpaid_fine
                FROM issued_books
                WHERE student_id = %s AND is_paid = 0 AND fine_amount > 0
                """,
                (student_id,),
            )
            unpaid_fine = float(cursor.fetchone()["unpaid_fine"])

            if unpaid_fine > 0:
                cursor.close()
                connection.close()
                flash("Cannot issue book. Student has unpaid fine.", "error")
                return redirect(url_for("issue"))

            cursor.execute(
                """
                SELECT COUNT(*) AS active_issued
                FROM issued_books
                WHERE student_id = %s AND returned_date IS NULL
                """,
                (student_id,),
            )
            active_issued_count = cursor.fetchone()["active_issued"]
            max_allowed = get_max_books_per_student()
            if active_issued_count >= max_allowed:
                cursor.close()
                connection.close()
                flash(f"Cannot issue book. Student reached max limit ({max_allowed}).", "error")
                return redirect(url_for("issue"))

            cursor.execute("SELECT quantity FROM books WHERE id = %s AND is_active = 1", (book_id,))
            book = cursor.fetchone()

            if not book or book["quantity"] <= 0:
                cursor.close()
                connection.close()
                flash("Cannot issue book. No stock available.", "error")
                return redirect(url_for("issue"))

            issue_date = date.today()
            due_date = issue_date + timedelta(days=days)

            insert_cursor = connection.cursor()
            insert_cursor.execute(
                """
                INSERT INTO issued_books (student_id, book_id, issue_date, due_date, status)
                VALUES (%s, %s, %s, %s, 'issued')
                """,
                (student_id, book_id, issue_date, due_date),
            )
            insert_cursor.execute(
                "UPDATE books SET quantity = quantity - 1 WHERE id = %s",
                (book_id,),
            )
            connection.commit()

            insert_cursor.close()
            cursor.close()
            connection.close()
            log_activity(session["user_id"], f"Book issued to student_id={student_id}, book_id={book_id}")
            flash("Book issued successfully.", "success")
            return redirect(url_for("issue"))

        if action == "return":
            issue_id = request.form.get("issue_id", "").strip()
            if not issue_id.isdigit():
                flash("Invalid return request.", "error")
                return redirect(url_for("issue"))

            issue_id = int(issue_id)
            return_date = date.today()

            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT id, book_id, due_date
                FROM issued_books
                WHERE id = %s AND returned_date IS NULL
                """,
                (issue_id,),
            )
            issue_record = cursor.fetchone()

            if not issue_record:
                cursor.close()
                connection.close()
                flash("Issue record not found or already returned.", "error")
                return redirect(url_for("issue"))

            fine_amount = calculate_fine(issue_record["due_date"], return_date)
            status = "returned" if fine_amount == 0 else "overdue"
            is_paid_value = 1 if fine_amount == 0 else 0

            update_cursor = connection.cursor()
            update_cursor.execute(
                """
                UPDATE issued_books
                SET returned_date = %s, fine_amount = %s, status = %s, is_paid = %s
                WHERE id = %s
                """,
                (return_date, fine_amount, status, is_paid_value, issue_id),
            )
            update_cursor.execute(
                "UPDATE books SET quantity = quantity + 1 WHERE id = %s",
                (issue_record["book_id"],),
            )
            connection.commit()

            update_cursor.close()
            cursor.close()
            connection.close()
            log_activity(session["user_id"], f"Book returned for issue_id={issue_id}")

            if fine_amount > 0:
                flash(f"Book returned. Fine generated: {fine_amount}", "success")
            else:
                flash("Book returned successfully.", "success")
            return redirect(url_for("issue"))

        if action == "pay_fine":
            issue_id = request.form.get("issue_id", "").strip()
            if issue_id.isdigit():
                connection = get_db_connection()
                cursor = connection.cursor()
                cursor.execute(
                    """
                    UPDATE issued_books
                    SET is_paid = 1, status = 'returned'
                    WHERE id = %s AND fine_amount > 0 AND returned_date IS NOT NULL
                    """,
                    (int(issue_id),),
                )
                connection.commit()
                cursor.close()
                connection.close()
                log_activity(session["user_id"], f"Admin marked fine paid for issue_id={issue_id}")
                flash("Fine marked as paid.", "success")
            return redirect(url_for("issue"))

    selected_filter = request.args.get("filter", "all")
    if selected_filter not in ["all", "issued", "overdue", "returned", "fine"]:
        selected_filter = "all"

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT id, username, full_name, register_number
        FROM users
        WHERE role = 'student' AND is_active = 1
        ORDER BY full_name, username
        """
    )
    students_list = cursor.fetchall()

    cursor.execute("SELECT id, title, author, isbn, quantity, image_url FROM books WHERE is_active = 1 ORDER BY title")
    books_list = cursor.fetchall()

    cursor.execute(
        """
        SELECT ib.id, u.username, u.full_name, u.register_number, b.title, ib.issue_date, ib.due_date, ib.returned_date,
               ib.fine_amount, ib.is_paid, ib.status
        FROM issued_books ib
        JOIN users u ON ib.student_id = u.id
        JOIN books b ON ib.book_id = b.id
        ORDER BY ib.id DESC
        """
    )
    issued_records = cursor.fetchall()

    for record in issued_records:
        due = record["due_date"]
        returned = record["returned_date"]
        if returned is None and date.today() > due:
            record["current_status"] = "overdue"
            record["live_fine"] = calculate_fine(due, date.today())
        elif returned is None:
            record["current_status"] = "issued"
            record["live_fine"] = 0.0
        else:
            record["current_status"] = "returned"
            record["live_fine"] = float(record["fine_amount"])

    overdue_page = get_page_number(request.args.get("overdue_page", 1))
    overdue_per_page = 10
    overdue_offset = (overdue_page - 1) * overdue_per_page

    cursor.execute(
        """
        SELECT COUNT(*) AS total_overdue
        FROM issued_books ib
        JOIN users u ON ib.student_id = u.id
        JOIN books b ON ib.book_id = b.id
        WHERE ib.returned_date IS NULL AND ib.due_date < CURDATE()
        """
    )
    total_overdue = cursor.fetchone()["total_overdue"]
    overdue_total_pages = ceil(total_overdue / overdue_per_page) if total_overdue > 0 else 1

    cursor.execute(
        """
        SELECT ib.id, u.username, u.full_name, u.register_number, b.title, ib.due_date
        FROM issued_books ib
        JOIN users u ON ib.student_id = u.id
        JOIN books b ON ib.book_id = b.id
        WHERE ib.returned_date IS NULL AND ib.due_date < CURDATE()
        ORDER BY ib.due_date ASC
        LIMIT %s OFFSET %s
        """,
        (overdue_per_page, overdue_offset),
    )
    overdue_records = cursor.fetchall()

    filtered_issued_records = issued_records
    if selected_filter == "issued":
        filtered_issued_records = [item for item in issued_records if item["returned_date"] is None]
    elif selected_filter == "overdue":
        filtered_issued_records = [item for item in issued_records if item["current_status"] == "overdue"]
    elif selected_filter == "returned":
        filtered_issued_records = [item for item in issued_records if item["returned_date"] is not None]
    elif selected_filter == "fine":
        filtered_issued_records = [item for item in issued_records if float(item["live_fine"]) > 0]

    page = get_page_number(request.args.get("page", 1))
    per_page = 10
    total_filtered = len(filtered_issued_records)
    total_pages = ceil(total_filtered / per_page) if total_filtered > 0 else 1
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    paginated_issued_records = filtered_issued_records[start_index:end_index]

    cursor.execute("SELECT IFNULL(SUM(fine_amount), 0) AS fine_collected FROM issued_books WHERE is_paid = 1")
    fine_collected = float(cursor.fetchone()["fine_collected"])

    cursor.close()
    connection.close()

    return render_template(
        "issue.html",
        students=students_list,
        books=books_list,
        issued_records=paginated_issued_records,
        overdue_records=overdue_records,
        fine_collected=fine_collected,
        selected_filter=selected_filter,
        page=page,
        total_pages=total_pages,
        overdue_page=overdue_page,
        overdue_total_pages=overdue_total_pages,
    )





# Route: Student pays own fine for a returned book.
@app.route("/student/fine/pay", methods=["POST"])
def student_pay_fine():
    if not is_logged_in() or is_admin():
        flash("Student access required.", "error")
        return redirect(url_for("login"))

    issue_id = request.form.get("issue_id", "").strip()
    if not issue_id.isdigit():
        flash("Invalid fine payment request.", "error")
        return redirect(url_for("my_books"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT id, student_id, fine_amount, returned_date
        FROM issued_books
        WHERE id = %s
        """,
        (int(issue_id),),
    )
    fine_record = cursor.fetchone()

    if not fine_record or fine_record["student_id"] != session["user_id"]:
        cursor.close()
        connection.close()
        flash("Fine record not found.", "error")
        return redirect(url_for("my_books"))

    if fine_record["returned_date"] is None or float(fine_record["fine_amount"]) <= 0:
        cursor.close()
        connection.close()
        flash("Fine payment is only allowed after return and when fine exists.", "error")
        return redirect(url_for("my_books"))

    update_cursor = connection.cursor()
    update_cursor.execute(
        """
        UPDATE issued_books
        SET is_paid = 1, status = 'returned'
        WHERE id = %s
        """,
        (int(issue_id),),
    )
    connection.commit()
    update_cursor.close()
    cursor.close()
    connection.close()

    log_activity(session["user_id"], f"Student paid fine for issue_id={issue_id}")
    flash("Fine marked as paid.", "success")
    return redirect(url_for("my_books"))


# Route: Student view of their own issued books and fines.
@app.route("/my-books")
def my_books():
    if not is_logged_in():
        flash("Please login first.", "error")
        return redirect(url_for("login"))
    if is_admin():
        return redirect(url_for("dashboard"))

    update_overdue_statuses()

    selected_filter = request.args.get("filter", "all")
    if selected_filter not in ["all", "issued", "overdue", "returned", "fine"]:
        selected_filter = "all"

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT id, full_name, register_number, course, email, phone
        FROM users
        WHERE id = %s
        """,
        (session["user_id"],),
    )
    student_profile = cursor.fetchone()

    cursor.execute(
        """
        SELECT ib.id, b.title, b.author, b.isbn, b.image_url, ib.issue_date, ib.due_date, ib.returned_date, ib.fine_amount, ib.is_paid
        FROM issued_books ib
        JOIN books b ON ib.book_id = b.id
        WHERE ib.student_id = %s
        ORDER BY ib.id DESC
        """,
        (session["user_id"],),
    )
    records = cursor.fetchall()

    for record in records:
        due = record["due_date"]
        returned = record["returned_date"]
        record["image_url"] = get_book_image(record.get("image_url"))
        if returned is None and date.today() > due:
            record["status"] = "overdue"
            record["display_fine"] = calculate_fine(due, date.today())
        elif returned is None:
            record["status"] = "issued"
            record["display_fine"] = 0.0
        else:
            record["status"] = "returned" if record["is_paid"] == 1 else "overdue"
            record["display_fine"] = 0.0 if record["is_paid"] == 1 else float(record["fine_amount"])

    total_issued_books = len(records)
    overdue_books = len([record for record in records if record["status"] == "overdue"])
    returned_books = len([record for record in records if record["status"] == "returned"])
    total_fine = round(sum(float(record["display_fine"]) for record in records if record["is_paid"] == 0), 2)
    paid_fine_total = round(sum(float(record["fine_amount"]) for record in records if record["is_paid"] == 1), 2)
    fine_breakdown = [
        {
            "book_name": record["title"],
            "status": record["status"],
            "fine": float(record["display_fine"]),
        }
        for record in records
        if float(record["display_fine"]) > 0
    ]
    paid_fine_breakdown = [
        {
            "book_name": record["title"],
            "issue_date": record["issue_date"],
            "returned_date": record["returned_date"],
            "fine_paid": float(record["fine_amount"]),
        }
        for record in records
        if record["is_paid"] == 1 and float(record["fine_amount"]) > 0
    ]
    previous_books = [
        {
            "book_name": record["title"],
            "issue_date": record["issue_date"],
            "due_date": record["due_date"],
            "returned_date": record["returned_date"],
            "status": record["status"],
        }
        for record in records
        if record["returned_date"] is not None
    ]
    fine_per_day = get_fine_per_day()

    available_page = get_page_number(request.args.get("available_page", 1))
    available_per_page = 10
    available_offset = (available_page - 1) * available_per_page
    available_category = request.args.get("category", "").strip()

    available_count_sql = "SELECT COUNT(*) AS total_available FROM books WHERE quantity > 0 AND is_active = 1"
    available_count_params = []
    if available_category:
        available_count_sql += " AND category = %s"
        available_count_params.append(available_category)
    cursor.execute(available_count_sql, tuple(available_count_params))
    total_available = cursor.fetchone()["total_available"]
    available_total_pages = ceil(total_available / available_per_page) if total_available > 0 else 1

    available_sql = """
        SELECT id, title, author, isbn, quantity, image_url, description, category
        FROM books
        WHERE quantity > 0 AND is_active = 1
    """
    available_params = []
    if available_category:
        available_sql += " AND category = %s"
        available_params.append(available_category)
    available_sql += " ORDER BY title LIMIT %s OFFSET %s"
    available_params.extend([available_per_page, available_offset])
    cursor.execute(available_sql, tuple(available_params))
    available_books = cursor.fetchall()
    for book in available_books:
        book["image_url"] = get_book_image(book.get("image_url"))

    cursor.execute(
        """
        SELECT DISTINCT category
        FROM books
        WHERE is_active = 1 AND category IS NOT NULL AND category <> ''
        ORDER BY category
        """
    )
    available_categories = [row["category"] for row in cursor.fetchall()]

    cursor.execute(
        """
        SELECT COUNT(*) AS active_issued
        FROM issued_books
        WHERE student_id = %s AND returned_date IS NULL
        """,
        (session["user_id"],),
    )
    active_issued = cursor.fetchone()["active_issued"]

    cursor.execute(
        """
        SELECT COUNT(*) AS active_overdue
        FROM issued_books
        WHERE student_id = %s AND returned_date IS NULL AND due_date < CURDATE()
        """,
        (session["user_id"],),
    )
    active_overdue = cursor.fetchone()["active_overdue"]

    cursor.execute(
        """
        SELECT COUNT(*) AS due_soon_count
        FROM issued_books
        WHERE student_id = %s
          AND returned_date IS NULL
          AND due_date >= CURDATE()
          AND due_date <= DATE_ADD(CURDATE(), INTERVAL 2 DAY)
        """,
        (session["user_id"],),
    )
    due_soon_count = cursor.fetchone()["due_soon_count"]

    cursor.execute(
        """
        SELECT IFNULL(SUM(fine_amount), 0) AS unpaid_fine
        FROM issued_books
        WHERE student_id = %s AND is_paid = 0
        """,
        (session["user_id"],),
    )
    unpaid_fine = float(cursor.fetchone()["unpaid_fine"])

    cursor.close()
    connection.close()

    filtered_records = records
    if selected_filter == "issued":
        filtered_records = [item for item in records if item["returned_date"] is None]
    elif selected_filter == "overdue":
        filtered_records = [item for item in records if item["status"] == "overdue"]
    elif selected_filter == "returned":
        filtered_records = [item for item in records if item["returned_date"] is not None]
    elif selected_filter == "fine":
        filtered_records = [item for item in records if float(item["display_fine"]) > 0 and item["is_paid"] == 0]

    page = get_page_number(request.args.get("page", 1))
    per_page = 10
    total_filtered = len(filtered_records)
    total_pages = ceil(total_filtered / per_page) if total_filtered > 0 else 1
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    paginated_records = filtered_records[start_index:end_index]

    fine_page = get_page_number(request.args.get("fine_page", 1))
    fine_per_page = 10
    fine_total = len(fine_breakdown)
    fine_total_pages = ceil(fine_total / fine_per_page) if fine_total > 0 else 1
    fine_start = (fine_page - 1) * fine_per_page
    fine_breakdown_page = fine_breakdown[fine_start : fine_start + fine_per_page]

    paid_page = get_page_number(request.args.get("paid_page", 1))
    paid_per_page = 10
    paid_total = len(paid_fine_breakdown)
    paid_total_pages = ceil(paid_total / paid_per_page) if paid_total > 0 else 1
    paid_start = (paid_page - 1) * paid_per_page
    paid_fine_breakdown_page = paid_fine_breakdown[paid_start : paid_start + paid_per_page]

    history_page = get_page_number(request.args.get("history_page", 1))
    history_per_page = 10
    history_total = len(previous_books)
    history_total_pages = ceil(history_total / history_per_page) if history_total > 0 else 1
    history_start = (history_page - 1) * history_per_page
    previous_books_page = previous_books[history_start : history_start + history_per_page]

    return render_template(
        "issue.html",
        student_view=True,
        my_records=paginated_records,
        available_books=available_books,
        student_profile=student_profile,
        total_issued_books=total_issued_books,
        overdue_books=overdue_books,
        returned_books=returned_books,
        total_fine=total_fine,
        paid_fine_total=paid_fine_total,
        fine_per_day=fine_per_day,
        fine_breakdown=fine_breakdown_page,
        paid_fine_breakdown=paid_fine_breakdown_page,
        previous_books=previous_books_page,
        active_issued=active_issued,
        active_overdue=active_overdue,
        due_soon_count=due_soon_count,
        unpaid_fine=unpaid_fine,
        selected_filter=selected_filter,
        page=page,
        total_pages=total_pages,
        available_page=available_page,
        available_total_pages=available_total_pages,
        available_categories=available_categories,
        available_category=available_category,
        fine_page=fine_page,
        fine_total_pages=fine_total_pages,
        paid_page=paid_page,
        paid_total_pages=paid_total_pages,
        history_page=history_page,
        history_total_pages=history_total_pages,
    )


if __name__ == "__main__":
    ensure_upload_folder()
    ensure_books_image_column()
    ensure_books_description_column()
    ensure_books_category_column()
    ensure_settings_max_books_column()
    ensure_user_profile_columns()
    ensure_soft_delete_columns()
    ensure_activity_logs_table()
    ensure_default_admin()
    seed_sample_data()
    app.run(debug=True)
