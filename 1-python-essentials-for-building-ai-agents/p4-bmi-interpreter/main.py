def main():
    try:
        weight = float(input("Enter weight (in kg): "))
        height_cm = float(input("Enter height (in cm): "))

        if height_cm <= 0:
            print("Height must be greater than 0.")
            return

        # Convert cm to meters
        height = height_cm / 100

        # BMI calculation
        bmi = weight / (height ** 2)

        # Classification
        if bmi < 18.5:
            category = "Underweight"
        elif bmi < 25:
            category = "Normal weight"
        elif bmi < 30:
            category = "Overweight"
        else:
            category = "Obesity"

        print(f"\nBMI: {bmi:.2f}")
        print(f"Category: {category}")

    except ValueError:
        print("Invalid input! Please enter numeric values.")


if __name__ == "__main__":
    main()