def main():
    movies = [
        ("Vikram", 1995, 174, "Action"),
        ("Master", 2021, 179, "Action"),
        ("96", 2018, 158, "Romance"),
        ("Asuran", 2019, 141, "Drama"),
        ("Enthiran", 2010, 155, "Sci-Fi"),
        ("Vikram", 2022, 174, "Action")
    ]

    print("🎥 Kollywood Movie Collection Loaded!\n")

    unique_titles = {movie[0] for movie in movies}
    print("🔥 Unique Movie Titles:")
    for title in unique_titles:
        print("-", title)

    movie_dict = {}
    for title, year, duration, genre in movies:
        movie_dict[title] = (year, duration, genre)

    print("\n🔍 Search Movie")
    search_title = input("Enter movie title: ")

    if search_title in movie_dict:
        year, duration, genre = movie_dict[search_title]
        print(f"🎬 {search_title} → Year: {year}, Duration: {duration} mins, Genre: {genre}")
    else:
        print("❌ Movie not found da!")

    print("\n✏️ Update Movie Genre")
    update_title = input("Enter movie title to update: ")

    if update_title in movie_dict:
        year, duration, old_genre = movie_dict[update_title]
        new_genre = input("Enter new genre: ")

        movie_dict[update_title] = (year, duration, new_genre)
        print(f"✅ Genre updated for {update_title} from {old_genre} → {new_genre}")
    else:
        print("❌ Movie illa boss!")

    print("\n📊 Movie Analysis")

    print("Total unique movies:", len(movie_dict))

    unique_genres = {details[2] for details in movie_dict.values()}
    print("Unique genres:", unique_genres)

    recent_movies = [title for title, details in movie_dict.items() if details[0] > 2000]
    print("Movies after 2000:", recent_movies)


if __name__ == "__main__":
    main()