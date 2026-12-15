"""Connection settings for the local MySQL server.

Edit MYSQL_PASSWORD to match the password configured for your MySQL user.
For a school computer, host/user/database can normally remain as shown.
"""

MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = ""  # Enter your MySQL root password between the quotes, if you set one.
MYSQL_DATABASE = "society_simulation"
MYSQL_PORT = 3306


def get_mysql_config(include_database=True):
    """Return a fresh mysql.connector connection dictionary."""
    config = {
        "host": MYSQL_HOST,
        "user": MYSQL_USER,
        "password": MYSQL_PASSWORD,
        "port": MYSQL_PORT,
    }
    if include_database:
        config["database"] = MYSQL_DATABASE
    return config
