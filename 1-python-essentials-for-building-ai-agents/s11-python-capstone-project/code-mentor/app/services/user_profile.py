from app.models.schemas import ExperienceLevel, FeedbackRequest, UserProfile


class UserProfileStore:
    """In-memory user profiles for personalization (prototype)."""

    def __init__(self) -> None:
        self._profiles: dict[str, UserProfile] = {}

    def get_or_create(
        self,
        user_id: str,
        experience_level: ExperienceLevel = ExperienceLevel.intermediate,
    ) -> UserProfile:
        if user_id not in self._profiles:
            self._profiles[user_id] = UserProfile(
                user_id=user_id,
                experience_level=experience_level,
            )
        return self._profiles[user_id]

    def get(self, user_id: str) -> UserProfile | None:
        return self._profiles.get(user_id)

    def record_language(self, user_id: str, language: str) -> None:
        profile = self.get_or_create(user_id)
        lang = language.lower()
        if lang not in profile.languages_used:
            profile.languages_used.append(lang)

    def apply_feedback(self, feedback: FeedbackRequest) -> UserProfile:
        profile = self.get_or_create(feedback.user_id)
        count = profile.feedback_count
        profile.feedback_count += 1
        profile.average_rating = (
            (profile.average_rating * count) + feedback.rating
        ) / profile.feedback_count
        if feedback.preferred_style:
            profile.preferred_style = feedback.preferred_style
        return profile

    def personalization_hint(self, user_id: str | None) -> str | None:
        if not user_id:
            return None
        profile = self.get(user_id)
        if not profile or profile.feedback_count == 0:
            return None
        langs = ", ".join(profile.languages_used) or "various"
        return (
            f"User prefers {profile.preferred_style} explanations "
            f"(avg rating {profile.average_rating:.1f}/5). "
            f"Often works in: {langs}."
        )


profile_store = UserProfileStore()
