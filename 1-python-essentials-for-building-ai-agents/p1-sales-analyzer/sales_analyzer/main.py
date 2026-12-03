from file_operations import read_sales_file
from data_validator import validate_record
from logger_config import setup_logger

from exceptions import (
    InvalidDataError,
    FileProcessingError
)

logger = setup_logger()


def generate_summary():

    logger.info(
        "Sales Analyzer Application Started"
    )

    total_sales = 0
    valid_transactions = 0

    try:

        # Read file
        records = read_sales_file(
            "../data/sales_data.txt"
        )

        logger.info(
            "Sales data file read successfully"
        )

        validated_records = []

        # Validate records
        for record in records:

            try:

                valid_record = validate_record(
                    record
                )

                validated_records.append(
                    valid_record
                )

                total_sales += (
                    valid_record["amount"]
                )

                valid_transactions += 1

                logger.info(
                    f"Validated record: "
                    f"{valid_record}"
                )

            except InvalidDataError as error:

                logger.error(error)

        # Generate summary
        summary = (
            "========== SALES SUMMARY ==========\n"
            f"Total Valid Transactions: "
            f"{valid_transactions}\n"
            f"Total Sales Amount: "
            f"₹{total_sales}\n"
        )

        # Write summary to file
        with open(
            "sales_summary.txt",
            "w",
            encoding="utf-8"
        ) as summary_file:

            summary_file.write(summary)

        logger.info(
            "Summary report generated successfully"
        )

        print("\n" + summary)

    except FileProcessingError as error:

        logger.critical(error)

        print(
            f"File Processing Error: {error}"
        )

    except Exception as error:

        logger.exception(
            "Unexpected error occurred"
        )

        print(
            f"Unexpected Error: {error}"
        )

    finally:

        logger.info(
            "Sales Analyzer Application Finished"
        )


if __name__ == "__main__":

    generate_summary()