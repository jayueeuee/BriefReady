"""SQLAlchemy engine, session management, and schema initialization."""

from collections.abc import Generator
import logging
from pathlib import Path
from typing import Any

import pymysql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import PROJECT_ROOT, Settings, get_settings

logger = logging.getLogger(__name__)


def build_mysql_connect_args(database_url: str, settings: Settings | None = None) -> dict[str, Any]:
    """Return PyMySQL connect_args (including TLS/SSL for cloud hosts like Aiven)."""
    cfg = settings or get_settings()
    parsed = make_url(database_url)
    host = (parsed.host or "").lower()
    connect_args: dict[str, Any] = {}

    if cfg.mysql_ssl_ca.strip():
        connect_args["ssl"] = {"ca": cfg.mysql_ssl_ca.strip()}
    elif cfg.mysql_ssl or host.endswith(".aivencloud.com"):
        connect_args["ssl"] = {"check_hostname": False}

    return connect_args


def split_sql_statements(sql_script: str) -> list[str]:
    """Strip SQL line comments and split an SQL script into executable statements."""
    cleaned_lines = [
        line for line in sql_script.splitlines() if not line.lstrip().startswith("--")
    ]
    cleaned_sql = "\n".join(cleaned_lines)
    return [stmt.strip() for stmt in cleaned_sql.split(";") if stmt.strip()]


def _resolve_schema_path(sql_file: Path | str | None, settings: Settings) -> Path:
    if sql_file is not None:
        candidate = Path(sql_file)
    else:
        candidate = Path(settings.sql_file)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    return candidate


def _open_mysql_connection(
    url_obj: URL,
    ssl_args: dict[str, Any],
    *,
    database: str | None = None,
    connect_timeout: int = 5,
) -> pymysql.connections.Connection:
    kwargs: dict[str, Any] = {
        "host": url_obj.host or "127.0.0.1",
        "port": url_obj.port or 3306,
        "user": url_obj.username or "",
        "password": url_obj.password or "",
        "charset": "utf8mb4",
        "autocommit": False,
        "connect_timeout": connect_timeout,
        **ssl_args,
    }
    if database:
        kwargs["database"] = database
    return pymysql.connect(**kwargs)


def initialize_database_from_schema(
    sql_file: Path | str | None = None,
    *,
    settings: Settings | None = None,
    connect_timeout: int = 5,
) -> dict[str, Any]:
    """Ensure the target MySQL database exists and apply idempotent tables from schema.sql."""
    cfg = settings or get_settings()
    connection: pymysql.connections.Connection | None = None

    try:
        cfg.validate_database_configuration()
        effective_url = cfg.effective_database_url
        url_obj = make_url(effective_url)

        if url_obj.get_backend_name() == "sqlite":
            return {
                "success": True,
                "database": url_obj.database or "sqlite",
                "statements_executed": 0,
                "message": "SQLite database configured; skipping MySQL schema initialization.",
            }

        schema_path = _resolve_schema_path(sql_file, cfg)
        if not schema_path.exists():
            raise FileNotFoundError(f"SQL schema file not found: {schema_path}")

        db_name = (url_obj.database or cfg.mysql_database or "").strip()
        if not db_name:
            raise ValueError("Target database name is missing in configuration.")

        statements = split_sql_statements(schema_path.read_text(encoding="utf-8"))
        ssl_args = build_mysql_connect_args(effective_url, cfg)
        safe_db_name = db_name.replace("`", "``")

        try:
            connection = _open_mysql_connection(
                url_obj, ssl_args, database=None, connect_timeout=connect_timeout
            )
            with connection.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{safe_db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                cursor.execute(f"USE `{safe_db_name}`")
        except pymysql.MySQLError as create_exc:
            # Managed MySQL providers may restrict CREATE DATABASE when the DB already exists.
            if connection is not None and connection.open:
                connection.close()
                connection = None
            logger.debug(
                "Server-level CREATE DATABASE skipped (%s); connecting directly to '%s'.",
                type(create_exc).__name__,
                db_name,
            )
            connection = _open_mysql_connection(
                url_obj, ssl_args, database=db_name, connect_timeout=connect_timeout
            )

        with connection.cursor() as cursor:
            for statement in statements:
                cursor.execute(statement)

        connection.commit()
        return {
            "success": True,
            "database": db_name,
            "statements_executed": len(statements),
            "message": f"Connected to MySQL and initialized '{db_name}' from {schema_path.name}.",
        }
    except Exception as exc:
        if connection is not None and connection.open:
            connection.rollback()
        logger.warning("Database schema initialization failed: %s", exc)
        return {
            "success": False,
            "message": str(exc),
        }
    finally:
        if connection is not None and connection.open:
            connection.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine configured for MySQL or SQLite (for tests)."""
    settings = get_settings()
    url = database_url or settings.effective_database_url
    connect_args: dict[str, Any] = {}
    engine_kwargs: dict[str, Any] = {"pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        connect_args.update(build_mysql_connect_args(url, settings))
        engine_kwargs["pool_recycle"] = 1800
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    return create_engine(url, connect_args=connect_args, **engine_kwargs)


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    get_settings().validate_database_configuration()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection(db: Session | None = None) -> tuple[bool, str]:
    """Verify database connectivity with a lightweight SELECT 1 query."""
    if db is None:
        get_settings().validate_database_configuration()
    try:
        if db is not None:
            db.execute(text("SELECT 1"))
            return True, "connected"
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            return True, "connected"
    except Exception as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        return False, "unavailable"
