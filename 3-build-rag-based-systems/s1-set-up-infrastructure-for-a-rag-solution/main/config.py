"""
AutoMind Motors 

Centralized configuration and logging setup for the RAG ingestion pipeline.
"""

import os
import logging
import sys
from typing import Dict, Any
from urllib.parse import quote_plus
from dotenv import load_dotenv


def setup_logging(level: int = logging.INFO):
    """
    Configure logging for the application (console only)
    
    Args:
        level: Logging level (default: INFO)
    """
    # Windows consoles often default to a non-UTF-8 codepage (e.g. cp1252),
    # which raises UnicodeEncodeError on emoji used in log messages elsewhere.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ],
        force=True  # Override any existing configuration
    )
    
    # Suppress noisy loggers
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("watchfiles").setLevel(logging.WARNING)
    logging.getLogger("watchfiles.main").setLevel(logging.WARNING)


# Initialize logging and create logger instance
setup_logging()
logger = logging.getLogger(__name__)


def load_config() -> Dict[str, Any]:
    """Load configuration from environment variables"""
    logger = logging.getLogger(__name__)

    logger.info("Loading configuration from environment...")

    load_dotenv()

    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_name = os.getenv("DB_NAME")

    # Percent-encode user/password so special characters (e.g. "@", ":")
    # don't break the connection URL's authority component.
    db_user_enc = quote_plus(db_user) if db_user else db_user
    db_password_enc = quote_plus(db_password) if db_password else db_password

    database_url = f"postgresql+psycopg://{db_user_enc}:{db_password_enc}@{db_host}:{db_port}/{db_name}"

    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    azure_api_key = os.getenv("AZURE_OPENAI_API_KEY")
    azure_embedding_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")
    collection_name = os.getenv("COLLECTION_NAME", "automind_embedding")

    config = {
        "database_url": database_url,
        "azure_endpoint": azure_endpoint,
        "azure_api_key": azure_api_key,
        "azure_embedding_deployment": azure_embedding_deployment,
        "api_version": api_version,
        "collection_name": collection_name,
    }

    required = {
        "AZURE_OPENAI_API_KEY": azure_api_key,
        "AZURE_OPENAI_ENDPOINT": azure_endpoint,
        "AZURE_OPENAI_DEPLOYMENT": azure_embedding_deployment,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        logger.error(f"Missing required environment variables: {', '.join(missing)}")
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")

    logger.info(
        f"Configuration loaded successfully | embedding_deployment={azure_embedding_deployment} "
        f"| azure_endpoint={azure_endpoint} | database={db_host}:{db_port}/{db_name} "
        f"| collection={collection_name}"
    )

    return config