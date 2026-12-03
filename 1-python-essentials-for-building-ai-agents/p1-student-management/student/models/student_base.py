class Student:
    """
    Base Student class
    """

    def __init__(self, name, age, course, marks):
        self.name = name
        self.age = age
        self.course = course
        self.marks = marks

    def calculate_grade(self):
        """
        Calculate grade based on marks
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

    def __str__(self):
        """
        Readable object representation
        """

        return (
            f"Student(Name: {self.name}, "
            f"Age: {self.age}, "
            f"Course: {self.course}, "
            f"Marks: {self.marks}, "
            f"Grade: {self.calculate_grade()})"
        )

    def __eq__(self, other):
        """
        Compare two student objects
        """

        return (
            self.name == other.name and
            self.age == other.age and
            self.course == other.course and
            self.marks == other.marks
        )


class GraduateStudent(Student):
    """
    Derived GraduateStudent class
    """

    def __init__(
        self,
        name,
        age,
        course,
        marks,
        thesis_title
    ):
        super().__init__(name, age, course, marks)

        self.thesis_title = thesis_title

    def __str__(self):

        return (
            f"GraduateStudent(Name: {self.name}, "
            f"Course: {self.course}, "
            f"Marks: {self.marks}, "
            f"Grade: {self.calculate_grade()}, "
            f"Thesis: {self.thesis_title})"
        )