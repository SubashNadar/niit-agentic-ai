"""Sample file with a common bug — use with action=debug."""


def divide(a, b):
    return a / b


def average(numbers):
    total = 0
    for n in numbers:
        total += n
    return divide(total, len(numbers))


if __name__ == "__main__":
  # Crashes when numbers is empty (ZeroDivisionError)
    print(average([]))
