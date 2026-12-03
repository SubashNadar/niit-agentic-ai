def main():
    try:
        num = int(input("Enter a number: "))
        
        # Handle negative numbers
        is_negative = num < 0
        num = abs(num)

        reversed_num = 0

        # Special case: input = 0
        if num == 0:
            reversed_num = 0
        else:
            while num != 0:
                digit = num % 10
                reversed_num = reversed_num * 10 + digit
                num = num // 10

        # Restore sign
        if is_negative:
            reversed_num = -reversed_num

        # Print only result (as per problem)
        print(reversed_num)

    except ValueError:
        print("Invalid input! Please enter an integer.")


if __name__ == "__main__":
    main()