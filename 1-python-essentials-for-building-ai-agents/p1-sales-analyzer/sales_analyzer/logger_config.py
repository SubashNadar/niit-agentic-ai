import logging
import os


def setup_logger():

    # Create logs folder if not exists
    if not os.path.exists("logs"):
        os.makedirs("logs")

    logger = logging.getLogger("SalesAnalyzer")

    logger.setLevel(logging.INFO)

    # Prevent duplicate handlers
    if not logger.handlers:

        # File Handler
        file_handler = logging.FileHandler(
            "logs/app.log"
        )

        # Console Handler
        console_handler = logging.StreamHandler()

        # Log Format
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )

        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    return logger