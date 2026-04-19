def main():
    try:
        num = input("Enter an 8-digit number: ").strip()

        if not num.isdigit() or len(num) != 8:
            print("Invalid input! Please enter exactly 8 digits.")
            return

        even_sum = 0
        odd_sum = 0

        for digit in num:
            d = int(digit)
            if d % 2 == 0:
                even_sum += d
            else:
                odd_sum += d

        print(f"Sum of even digits: {even_sum}")
        print(f"Sum of odd digits: {odd_sum}")

    except ValueError:
        print("Invalid input!")


if __name__ == "__main__":
    main()