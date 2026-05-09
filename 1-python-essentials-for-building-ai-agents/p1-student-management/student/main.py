from models.student_base import (
    Student,
    GraduateStudent
)

from models.student_record import StudentRecord

from models.student_model import StudentModel

from pydantic import ValidationError
import json

print("\n========== STANDARD CLASS ==========\n")

student1 = Student(
    "Rahul",
    20,
    "Computer Science",
    88
)

student2 = GraduateStudent(
    "Ananya",
    24,
    "Data Science",
    92,
    "AI in Healthcare"
)

print(student1)
print(student2)

# Compare Objects
print("\nStudent Comparison:")
print(student1 == student1)

# ---------------------------------------------------
# Step 2: Dataclass Example
# ---------------------------------------------------

print("\n========== DATACLASS ==========\n")

record = StudentRecord(
    "Priya",
    21,
    "Electronics",
    79
)

print(f"Enrollment ID: {record.enrollment_id}")
print(f"Name: {record.name}")
print(f"Grade: {record.calculate_grade()}")

# ---------------------------------------------------
# Step 3: Pydantic Validation
# ---------------------------------------------------

print("\n========== PYDANTIC MODEL ==========\n")

try:

    validated_student = StudentModel(
        name="Arjun",
        age=19,
        course="Mechanical",
        marks=85,
        guardian_number="9876543210"
    )

    print("Validated Student Data:")
    print(validated_student)

    # Convert to Dictionary
    print("\nDictionary Format:")
    print(validated_student.model_dump())

    # Convert to JSON
    print("\nJSON Format:")
    print(
        validated_student.model_dump_json(
            indent=4
        )
    )

except ValidationError as error:

    print("Validation Error:")
    print(error)