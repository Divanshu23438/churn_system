"""Interactive database and application role setup for TeleGuard Enterprise (Phase 2).

Safely connects to PostgreSQL as superuser, creates the restricted `teleguard_app`
role and `teleguard_db` database, grants least-privilege permissions, and writes
the local untracked backend/.env configuration.
"""

from __future__ import annotations

import getpass
import os
from pathlib import Path
import secrets
import sys

import psycopg
from psycopg import sql

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
ENV_PATH = BASE_DIR / ".env"

ROLE_NAME = "teleguard_app"
DB_NAME = "teleguard_db"


def _sanitize_error(error_msg: str, secrets_to_mask: list[str]) -> str:
    """Mask secret values from error messages to prevent credential leakage."""
    sanitized = error_msg
    for secret in secrets_to_mask:
        if secret and len(secret) > 2:
            sanitized = sanitized.replace(secret, "******")
    return sanitized


def main() -> None:
    print("=" * 70)
    print("TeleGuard Enterprise - Native PostgreSQL Database & Role Setup (Phase 2)")
    print("=" * 70)
    print("This utility will connect to your local PostgreSQL server as 'postgres'")
    print(f"and create the restricted '{ROLE_NAME}' user and '{DB_NAME}' database.\n")

    # 1. Obtain postgres superuser password securely
    pg_pass_file = BASE_DIR / ".pg_pass"
    postgres_password = ""
    if pg_pass_file.is_file():
        postgres_password = pg_pass_file.read_text(encoding="utf-8").strip()
        try:
            pg_pass_file.unlink()  # securely remove immediately
        except Exception:
            pass
        print("[INFO] Read superuser credentials from secure local file and removed file.")
    elif os.getenv("PGPASSWORD"):
        postgres_password = os.getenv("PGPASSWORD", "").strip()
    elif os.getenv("POSTGRES_PASSWORD"):
        postgres_password = os.getenv("POSTGRES_PASSWORD", "").strip()
    else:
        try:
            postgres_password = getpass.getpass("Enter PostgreSQL 'postgres' superuser password (typing hidden): ")
        except (KeyboardInterrupt, EOFError):
            print("\nSetup aborted: No interactive terminal input available.")
            print("Please provide credentials via backend/.pg_pass or run interactively in terminal.")
            sys.exit(1)

    if not postgres_password:
        print("[ERROR] Superuser password cannot be empty.")
        sys.exit(1)

    # 2. Prompt for application user password or auto-generate
    app_password = ""
    app_pass_file = BASE_DIR / ".app_pass"
    if app_pass_file.is_file():
        app_password = app_pass_file.read_text(encoding="utf-8").strip()
        try:
            app_pass_file.unlink()
        except Exception:
            pass
        print("[INFO] Read application password from secure local file and removed file.")
    elif os.getenv("APP_PASSWORD"):
        app_password = os.getenv("APP_PASSWORD", "").strip()
    else:
        try:
            app_password_input = getpass.getpass(
                f"Enter password for '{ROLE_NAME}' (leave blank to auto-generate secure 32-char password): "
            )
            if app_password_input.strip():
                app_password = app_password_input.strip()
                print(f"[INFO] Using user-provided password for '{ROLE_NAME}'.")
        except (KeyboardInterrupt, EOFError):
            pass

    if not app_password:
        app_password = secrets.token_urlsafe(24)
        print(f"[INFO] Auto-generated secure cryptographically random password for '{ROLE_NAME}'.")

    # 3. Connect to PostgreSQL server as superuser
    print("\n[1/5] Connecting to PostgreSQL server on 127.0.0.1:5432 as 'postgres'...")
    try:
        conn = psycopg.connect(
            host="127.0.0.1",
            port=5432,
            user="postgres",
            password=postgres_password,
            dbname="postgres",
            autocommit=True,
        )
    except Exception as exc:
        masked_err = _sanitize_error(str(exc), [postgres_password, app_password])
        print(f"[ERROR] Failed to connect to PostgreSQL as 'postgres': {masked_err}")
        print("Please verify that the service is running and the password is correct.")
        sys.exit(1)

    with conn:
        with conn.cursor() as cur:
            # Query server version
            cur.execute("SELECT version();")
            version_row = cur.fetchone()
            version_str = version_row[0] if version_row else "Unknown"
            print(f"[INFO] Server Version: {version_str}")

            # 4. Create or update restricted role teleguard_app
            print(f"\n[2/5] Setting up application role '{ROLE_NAME}' (least privilege)...")
            cur.execute(
                "SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = %s;",
                (ROLE_NAME,),
            )
            role_exists = cur.fetchone() is not None

            try:
                if not role_exists:
                    cur.execute(
                        sql.SQL(
                            "CREATE ROLE {role} WITH LOGIN PASSWORD {password} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;"
                        ).format(
                            role=sql.Identifier(ROLE_NAME),
                            password=sql.Literal(app_password),
                        )
                    )
                    print(f"[SUCCESS] Role '{ROLE_NAME}' created successfully.")
                else:
                    cur.execute(
                        sql.SQL(
                            "ALTER ROLE {role} WITH PASSWORD {password} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;"
                        ).format(
                            role=sql.Identifier(ROLE_NAME),
                            password=sql.Literal(app_password),
                        )
                    )
                    print(f"[INFO] Existing role '{ROLE_NAME}' updated with new credentials.")

                # Verify role attributes
                cur.execute(
                    """
                    SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit
                    FROM pg_catalog.pg_roles
                    WHERE rolname = %s;
                    """,
                    (ROLE_NAME,),
                )
                attr = cur.fetchone()
                if attr:
                    canlogin, superuser, createdb, createrole, inherit = attr
                    print(
                        f"[VERIFIED] Role '{ROLE_NAME}' attributes: "
                        f"LOGIN={canlogin}, SUPERUSER={superuser}, CREATEDB={createdb}, "
                        f"CREATEROLE={createrole}, INHERIT={inherit}"
                    )
                    if superuser or createdb or createrole:
                        print(f"[WARNING] Role '{ROLE_NAME}' has elevated privileges that violate least privilege.")
            except Exception as exc:
                masked_err = _sanitize_error(str(exc), [postgres_password, app_password])
                print(f"[ERROR] Role creation/alteration failed: {masked_err}")
                sys.exit(1)

            # 5. Create teleguard_db database owned by teleguard_app
            print(f"\n[3/5] Setting up database '{DB_NAME}' (UTF-8 encoding)...")
            cur.execute(
                """
                SELECT d.datname, pg_catalog.pg_get_userbyid(d.datdba) AS owner,
                       pg_catalog.pg_encoding_to_char(d.encoding) AS encoding
                FROM pg_catalog.pg_database d
                WHERE d.datname = %s;
                """,
                (DB_NAME,),
            )
            db_row = cur.fetchone()

            try:
                if db_row is None:
                    cur.execute(
                        sql.SQL("CREATE DATABASE {db} WITH OWNER = {owner} ENCODING = 'UTF8';").format(
                            db=sql.Identifier(DB_NAME),
                            owner=sql.Identifier(ROLE_NAME),
                        )
                    )
                    print(f"[SUCCESS] Database '{DB_NAME}' created successfully with owner '{ROLE_NAME}'.")
                else:
                    existing_owner, existing_encoding = db_row[1], db_row[2]
                    print(
                        f"[INFO] Existing database '{DB_NAME}' found: "
                        f"owner='{existing_owner}', encoding='{existing_encoding}'."
                    )
                    if existing_owner != ROLE_NAME:
                        cur.execute(
                            sql.SQL("ALTER DATABASE {db} OWNER TO {owner};").format(
                                db=sql.Identifier(DB_NAME),
                                owner=sql.Identifier(ROLE_NAME),
                            )
                        )
                        print(f"[SUCCESS] Database '{DB_NAME}' owner reassigned to '{ROLE_NAME}'.")
                    if existing_encoding.upper() != "UTF8":
                        print(
                            f"[WARNING] Database '{DB_NAME}' encoding is '{existing_encoding}', expected 'UTF8'."
                        )
                    else:
                        print(f"[VERIFIED] Database '{DB_NAME}' encoding is UTF-8.")
            except Exception as exc:
                masked_err = _sanitize_error(str(exc), [postgres_password, app_password])
                print(f"[ERROR] Database creation/alteration failed: {masked_err}")
                sys.exit(1)

    # 6. Grant schema permissions within teleguard_db
    print(f"\n[4/5] Granting schema privileges in '{DB_NAME}' to '{ROLE_NAME}'...")
    try:
        db_conn = psycopg.connect(
            host="127.0.0.1",
            port=5432,
            user="postgres",
            password=postgres_password,
            dbname=DB_NAME,
            autocommit=True,
        )
        with db_conn:
            with db_conn.cursor() as cur:
                # Grant database privileges
                cur.execute(
                    sql.SQL("GRANT ALL PRIVILEGES ON DATABASE {db} TO {role};").format(
                        db=sql.Identifier(DB_NAME),
                        role=sql.Identifier(ROLE_NAME),
                    )
                )
                # Grant public schema privileges
                cur.execute(
                    sql.SQL("GRANT ALL ON SCHEMA {schema} TO {role};").format(
                        schema=sql.Identifier("public"),
                        role=sql.Identifier(ROLE_NAME),
                    )
                )
                cur.execute(
                    sql.SQL(
                        "ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT ALL ON TABLES TO {role};"
                    ).format(
                        schema=sql.Identifier("public"),
                        role=sql.Identifier(ROLE_NAME),
                    )
                )
                cur.execute(
                    sql.SQL(
                        "ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT ALL ON SEQUENCES TO {role};"
                    ).format(
                        schema=sql.Identifier("public"),
                        role=sql.Identifier(ROLE_NAME),
                    )
                )
                print(f"[SUCCESS] Privileges granted on schema 'public' to '{ROLE_NAME}'.")
    except Exception as exc:
        masked_err = _sanitize_error(str(exc), [postgres_password, app_password])
        print(f"[WARNING] Schema privilege grant returned: {masked_err}")

    # 7. Write backend/.env configuration securely
    print(f"\n[5/5] Writing local untracked environment configuration to {ENV_PATH.name}...")
    db_url = f"postgresql+psycopg://{ROLE_NAME}:{app_password}@127.0.0.1:5432/{DB_NAME}"

    env_lines = [
        "# TeleGuard Enterprise Local Development Configuration",
        "# Automatically generated by setup_database_phase2.py",
        "# EXCLUDED FROM VERSION CONTROL VIA .gitignore",
        "",
        "ENVIRONMENT=development",
        "APP_ENV=development",
        "DEBUG=false",
        "LOG_LEVEL=INFO",
        "HOST=0.0.0.0",
        "PORT=8000",
        "",
        "AUTH_ENABLED=true",
        "AUTH_SECRET_KEY=teleguard-default-dev-secret-key-change-in-production-min32chars",
        "JWT_SECRET_KEY=teleguard-default-dev-secret-key-change-in-production-min32chars",
        "AUTH_ALGORITHM=HS256",
        "JWT_ALGORITHM=HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES=60",
        "",
        "ADMIN_USERNAME=admin",
        "ADMIN_PASSWORD=change-admin-password-in-production",
        "",
        "RATE_LIMIT_LOGIN_ATTEMPTS=5",
        "RATE_LIMIT_LOGIN_WINDOW_SECONDS=60",
        "RATE_LIMIT_LOCKOUT_SECONDS=300",
        "",
        "CSV_MAX_SIZE_MB=10",
        "MAX_UPLOAD_SIZE=10",
        "CSV_MAX_ROWS=10000",
        "",
        "DEFAULT_THRESHOLD=0.60",
        "LOW_RISK_UPPER=0.30",
        "HIGH_RISK_LOWER=0.60",
        "",
        f"DATABASE_URL={db_url}",
        f"POSTGRES_DB={DB_NAME}",
        f"POSTGRES_USER={ROLE_NAME}",
        f"POSTGRES_PASSWORD={app_password}",
        "",
    ]

    ENV_PATH.write_text("\n".join(env_lines), encoding="utf-8")
    print(f"[SUCCESS] Configured {ENV_PATH} (untracked file).")

    # 8. Test connection as teleguard_app
    print(f"\n--- Testing connection as restricted user '{ROLE_NAME}' ---")
    try:
        test_conn = psycopg.connect(
            host="127.0.0.1",
            port=5432,
            user=ROLE_NAME,
            password=app_password,
            dbname=DB_NAME,
        )
        with test_conn:
            with test_conn.cursor() as cur:
                cur.execute("SELECT 1;")
                res = cur.fetchone()[0]
                assert res == 1
                cur.execute("SELECT current_user, current_database();")
                u, d = cur.fetchone()
                print(f"[VERIFIED] Successfully connected as user '{u}' to database '{d}'. SELECT 1 passed!")
    except Exception as exc:
        masked_err = _sanitize_error(str(exc), [postgres_password, app_password])
        print(f"[ERROR] Verification connection failed: {masked_err}")
        sys.exit(1)

    # Clean password from local scope
    del postgres_password
    del app_password
    print("\n" + "=" * 70)
    print("PHASE 2 COMPLETED SUCCESSFULLY!")
    print(f"Database: {DB_NAME} (owner: {ROLE_NAME})")
    print("Configuration saved to backend/.env (untracked)")
    print("You may now proceed to Phase 3 (alembic upgrade head).")
    print("=" * 70)


if __name__ == "__main__":
    main()
