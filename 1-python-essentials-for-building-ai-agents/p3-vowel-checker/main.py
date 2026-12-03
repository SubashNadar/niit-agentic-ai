def main():
    char = input("Enter an alphabet: ").strip().lower()

    if len(char) != 1 or not char.isalpha():
        print("Invalid input! Please enter a single alphabet.")
        return

    if char in ['a', 'e', 'i', 'o', 'u']:
        print("Vowel")
    else:
        print("Consonant")


if __name__ == "__main__":
    main()