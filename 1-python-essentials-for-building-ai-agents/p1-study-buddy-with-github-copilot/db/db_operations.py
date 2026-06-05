"""Database connection and CRUD helpers for LLM query records."""

import logging
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db.query_model import Base, LLMQuery

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL not found in .env file!")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def create_tables() -> None:
    """Create database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def insert_query_record(user_query: str, llm_response: str) -> LLMQuery:
    """
    Insert a user query and LLM response into llm_queries_tbl.

    Args:
        user_query: The concept or question submitted by the user.
        llm_response: The explanation returned by the LLM.

    Returns:
        The persisted LLMQuery record.
    """
    session = SessionLocal()
    try:
        record = LLMQuery(user_query=user_query, llm_response=llm_response)
        session.add(record)
        session.commit()
        session.refresh(record)
        logger.info("Stored query record with id=%s", record.id)
        return record
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
