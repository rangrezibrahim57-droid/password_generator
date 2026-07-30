"""Application configuration for the Library Management System."""

# Flask secret key for session management.
SECRET_KEY = "change_this_to_a_strong_secret_key"

# MySQL database settings (update these values for your local MySQL Workbench setup).
DB_HOST = "localhost"
DB_USER = "root"
DB_PASSWORD = "root@123"
DB_NAME = "library_management_db"
DB_PORT = 3306

# Default admin account (created automatically only if no admin exists).
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_EMAIL = "admin@library.com"
DEFAULT_ADMIN_PASSWORD = "admin123"
