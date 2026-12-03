def print_movie_details(title, details):
    year, duration, genre = details
    print(f"{title} -> Year: {year}, Duration: {duration} mins, Genre: {genre}")


def main():
    movies = [
        ("Vikram", 1995, 174, "Action"),
        ("Master", 2021, 179, "Action"),
        ("96", 2018, 158, "Romance"),
        ("Asuran", 2019, 141, "Drama"),
        ("Enthiran", 2010, 155, "Sci-Fi"),
        ("Vikram", 2022, 174, "Action")
    ]

    print("Movie Collection Loaded\n")

    unique_titles = {movie[0].lower() for movie in movies}
    print("Unique Movie Titles:")
    for title in unique_titles:
        print("-", title)

    movie_dict = {}
    for title, year, duration, genre in movies:
        movie_dict[title.lower()] = (title, year, duration, genre)

    print("\nSearch Movie")
    search_title = input("Enter movie title: ").strip().lower()

    if search_title in movie_dict:
        original_title, year, duration, genre = movie_dict[search_title]
        print_movie_details(original_title, (year, duration, genre))
    else:
        print("Movie not found.")

    print("\nUpdate Movie Genre")
    update_title = input("Enter movie title to update: ").strip().lower()

    if update_title in movie_dict:
        original_title, year, duration, old_genre = movie_dict[update_title]

        new_genre = input("Enter new genre: ").strip()
        if not new_genre:
            print("Invalid genre input.")
            return

        movie_dict[update_title] = (original_title, year, duration, new_genre)
        print(f"Genre updated for {original_title}: {old_genre} -> {new_genre}")
    else:
        print("Movie not found. Update failed.")
    
    print("\nMovie Analysis")

    print("Total unique movies:", len(movie_dict))

    unique_genres = {details[3] for details in movie_dict.values()}
    print("Unique genres:", unique_genres)

    recent_movies = [
        details[0] for details in movie_dict.values() if details[1] > 2000
    ]
    print("Movies released after 2000:", recent_movies)


if __name__ == "__main__":
    main()