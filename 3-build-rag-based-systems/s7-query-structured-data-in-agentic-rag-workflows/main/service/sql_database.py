"""
SQL Database Service - Provides SQLDatabase wrapper for hospital operations
"""
import os
from dotenv import load_dotenv
from llama_index.core import SQLDatabase
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

load_dotenv()


def get_db_engine():
    """
    Create a SQLAlchemy engine for the configured Postgres database.
    
    Returns:
        SQLAlchemy engine instance
    
    """
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "password")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "hospital_analytics_db")

    connection_url = URL.create(
        "postgresql",
        username=db_user,
        password=db_password,
        host=db_host,
        port=int(db_port),
        database=db_name,
    )

    return create_engine(connection_url)


def get_sql_database(engine=None, include_tables=None):
    """
    Return a LlamaIndex SQLDatabase wrapper over the Postgres engine.
    
    By default it exposes the hospital operations tables.
    
    Args:
        engine: Optional SQLAlchemy engine. If None, will be created automatically.
        include_tables: Optional list of table names to include. If None, defaults to hospital operations tables.
    
    Returns:
        SQLDatabase instance configured with the engine and tables
    
    """
    if engine is None:
        engine = get_db_engine()

    if include_tables is None:
        include_tables = ["patients", "department_capacity"]

    return SQLDatabase(engine, include_tables=include_tables)
