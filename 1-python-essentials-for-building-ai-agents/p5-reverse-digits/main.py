def main():
    try:
        num = int(input("Enter a number: "))
        
        reversed_num = 0
        
        while num != 0:
            digit = num % 10
            reversed_num = reversed_num * 10 + digit
            num = num // 10
            
        print(f"Reversed number: {reversed_num}")

    except ValueError:
        print("Invalid input! Please enter an integer.")


if __name__ == "__main__":
    main()