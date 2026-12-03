# file_operations.py
# Handles file reading operations

from exceptions import FileProcessingError


def read_sales_file(filename):

    """
    Reads sales data from file
    """

    records = []

    try:

        with open(filename, "r") as file:

            for line in file:

                line = line.strip()

                if line:

                    record = line.split(",")

                    # Ensure correct format
                    if len(record) != 3:
                        raise FileProcessingError(
                            f"Incorrect format: {line}"
                        )

                    records.append(record)

        return records

    except FileNotFoundError:
        raise FileProcessingError(
            f"File '{filename}' not found."
        )