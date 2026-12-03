def main():
    try:
        num1 = float(input("Enter first number: "))
        num2 = float(input("Enter second number: "))

        print("\n--- Results ---")

        print(f"Addition: {num1} + {num2} = {num1 + num2}")

        print(f"Subtraction: {num1} - {num2} = {num1 - num2}")

        print(f"Multiplication: {num1} * {num2} = {num1 * num2}")

        if num2 != 0:
            print(f"Division: {num1} / {num2} = {num1 / num2}")
        else:
            print("Division: Cannot divide by zero")

        if num2 != 0:
            print(f"Modulus: {num1} % {num2} = {num1 % num2}")
        else:
            print("Modulus: Cannot divide by zero")

        print(f"Exponentiation: {num1} ** {num2} = {num1 ** num2}")

        if num2 != 0:
            print(f"Floor Division: {num1} // {num2} = {num1 // num2}")
        else:
            print("Floor Division: Cannot divide by zero")

    except ValueError:
        print("Invalid input! Please enter numeric values.")


if __name__ == "__main__":
    main()