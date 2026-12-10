"""Tests for schema.sql DDL completeness and database initialization helper."""

from pathlib import Path
from unittest.mock import MagicMock

import pymysql
import pytest

from backend.core.config import PROJECT_ROOT, Settings
from backend.database.connection import (
    build_mysql_connect_args,
    initialize_database_from_schema,
    split_sql_statements,
)
import backend.models  # noqa: F401
from backend.database.base import Base


def test_root_schema_sql_matches_all_orm_tables() -> None:
    schema_path = PROJECT_ROOT / "schema.sql"
    assert schema_path.exists(), "Project-root schema.sql must exist"

    statements = split_sql_statements(schema_path.read_text(encoding="utf-8"))
    assert len(statements) == len(Base.metadata.tables)

    combined_upper = "\n".join(statements).upper()
    for table_name in Base.metadata.tables:
        assert f"CREATE TABLE IF NOT EXISTS {table_name.upper()}" in combined_upper


def test_build_mysql_connect_args_enables_ssl_for_aiven() -> None:
    settings = Settings(_env_file=None, mysql_password="secret")
    aiven_args = build_mysql_connect_args(
        "mysql+pymysql://avnadmin:secret@mysql-test.g.aivencloud.com:23833/defaultdb",
        settings=settings,
    )
    assert "ssl" in aiven_args

    local_args = build_mysql_connect_args(
        "mysql+pymysql://user:secret@127.0.0.1:3306/briefready",
        settings=settings,
    )
    assert local_args == {}

    ca_settings = Settings(_env_file=None, mysql_password="secret", mysql_ssl_ca="/path/to/ca.pem")
    ca_args = build_mysql_connect_args(
        "mysql+pymysql://user:secret@127.0.0.1:3306/briefready",
        settings=ca_settings,
    )
    assert ca_args == {"ssl": {"ca": "/path/to/ca.pem"}}


def test_initialize_database_from_schema_creates_db_and_tables(monkeypatch: pytest.MonkeyPatch) -> None:
    executed_sql: list[str] = []

    mock_cursor = MagicMock()
    mock_cursor.execute.side_effect = lambda sql: executed_sql.append(sql)
    mock_cursor_cm = MagicMock()
    mock_cursor_cm.__enter__.return_value = mock_cursor
    mock_cursor_cm.__exit__.return_value = False

    mock_conn = MagicMock()
    mock_conn.open = True
    mock_conn.cursor.return_value = mock_cursor_cm

    connect_calls: list[dict] = []

    def fake_connect(**kwargs):
        connect_calls.append(kwargs)
        return mock_conn

    monkeypatch.setattr(pymysql, "connect", fake_connect)

    settings = Settings(
        _env_file=None,
        database_url="mysql+pymysql://avnadmin:secret@mysql-test.g.aivencloud.com:23833/defaultdb?charset=utf8mb4",
    )
    result = initialize_database_from_schema(settings=settings)

    assert result["success"] is True
    assert result["database"] == "defaultdb"
    assert result["statements_executed"] == len(Base.metadata.tables)
    assert len(connect_calls) == 1
    assert "ssl" in connect_calls[0]
    assert executed_sql[0].startswith("CREATE DATABASE IF NOT EXISTS `defaultdb`")
    assert executed_sql[1] == "USE `defaultdb`"
    for table_name in Base.metadata.tables:
        assert any(f"CREATE TABLE IF NOT EXISTS {table_name}" in sql for sql in executed_sql[2:])
    mock_conn.commit.assert_called_once()
    mock_conn.close.assert_called_once()


def test_initialize_database_from_schema_reports_missing_sql_file(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url="mysql+pymysql://user:secret@127.0.0.1:3306/briefready",
    )
    result = initialize_database_from_schema(tmp_path / "missing.sql", settings=settings)

    assert result["success"] is False
    assert "SQL schema file not found" in result["message"]
