from pydantic import (
    BaseModel,
    field_validator
)
from typing import Optional


class StudentModel(BaseModel):

    name: str
    age: int
    course: str
    marks: float
    guardian_number: str

    # -----------------------------
    # Name Validation
    # -----------------------------
    @field_validator("name")
    @classmethod
    def validate_name(cls, value):

        if not value.strip():
            raise ValueError(
                "Name cannot be empty"
            )

        return value

    # -----------------------------
    # Age Validation
    # -----------------------------
    @field_validator("age")
    @classmethod
    def validate_age(cls, value):

        if value <= 0 or value > 100:
            raise ValueError(
                "Age must be between 1 and 100"
            )

        return value

    # -----------------------------
    # Marks Validation
    # -----------------------------
    @field_validator("marks")
    @classmethod
    def validate_marks(cls, value):

        if value < 0 or value > 100:
            raise ValueError(
                "Marks must be between 0 and 100"
            )

        return value

    # -----------------------------
    # Guardian Number Validation
    # -----------------------------
    @field_validator("guardian_number")
    @classmethod
    def validate_guardian_number(cls, value):

        if not value.isdigit():
            raise ValueError(
                "Guardian number must contain digits only"
            )

        if len(value) != 10:
            raise ValueError(
                "Guardian number must be 10 digits"
            )

        return value