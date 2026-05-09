from dataclasses import dataclass, field
import random


@dataclass
class StudentRecord:
    """
    Dataclass for student records
    """

    name: str
    age: int
    course: str
    marks: float

    enrollment_id: str = field(init=False)

    def __post_init__(self):
        """
        Automatically generate enrollment ID
        """

        self.enrollment_id = (
            f"STU{random.randint(1000, 9999)}"
        )

    def calculate_grade(self):
        """
        Calculate grade
        """

        if self.marks >= 90:
            return "A+"
        elif self.marks >= 75:
            return "A"
        elif self.marks >= 60:
            return "B"
        elif self.marks >= 40:
            return "C"
        else:
            return "Fail"