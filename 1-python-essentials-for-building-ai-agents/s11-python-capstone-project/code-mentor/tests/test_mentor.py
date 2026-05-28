import io

from app.models.schemas import MentorAction
from app.services.mentor import MentorService
from app.services.user_profile import UserProfileStore
from app.utils.code_parser import detect_language_from_filename, validate_code_input


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_analyze_code_mock(client):
    payload = {
        "code": "def add(a, b):\n    return a + b",
        "language": "python",
        "action": "explain",
        "experience_level": "beginner",
    }
    response = client.post("/api/v1/analyze", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["action"] == "explain"
    assert body["language"] == "python"
    assert "summary" in body
    assert "explanation" in body
    assert body["provider"] in ("gemini", "ollama", "mock", "none")


def test_analyze_invalid_empty_code(client):
    response = client.post("/api/v1/analyze", json={"code": "", "language": "python"})
    assert response.status_code == 422


def test_analyze_file_upload(client):
    code = "function greet(name) { return `Hello, ${name}`; }"
    files = {"file": ("sample.js", io.BytesIO(code.encode()), "text/plain")}
    data = {"action": "debug", "experience_level": "intermediate", "language": "javascript"}
    response = client.post("/api/v1/analyze/file", files=files, data=data)
    assert response.status_code == 200
    assert response.json()["language"] == "javascript"


def test_feedback_and_profile(client):
    feedback = {
        "user_id": "dev-001",
        "rating": 5,
        "helpful": True,
        "preferred_style": "concise",
    }
    fb_response = client.post("/api/v1/feedback", json=feedback)
    assert fb_response.status_code == 200
    assert fb_response.json()["profile_updated"] is True

    profile_response = client.get("/api/v1/profile/dev-001")
    assert profile_response.status_code == 200
    assert profile_response.json()["preferred_style"] == "concise"


def test_profile_not_found(client):
    response = client.get("/api/v1/profile/unknown-user-xyz")
    assert response.status_code == 404


def test_python_syntax_warning():
    warnings = validate_code_input("def broken(\n    pass", "python")
    assert any("syntax" in w.lower() for w in warnings)


def test_detect_language_from_filename():
    assert detect_language_from_filename("app.py") == "python"
    assert detect_language_from_filename("Main.java") == "java"


def test_personalization_hint():
    from app.models.schemas import AnalyzeRequest, ExperienceLevel, FeedbackRequest

    store = UserProfileStore()
    store.apply_feedback(
        FeedbackRequest(user_id="u1", rating=4, helpful=True, preferred_style="detailed")
    )
    store.record_language("u1", "python")
    service = MentorService(profiles=store)
    req = AnalyzeRequest(
        code="x = 1",
        language="python",
        action=MentorAction.explain,
        experience_level=ExperienceLevel.intermediate,
        user_id="u1",
    )
    prompt = service._build_user_prompt(  # noqa: SLF001
        req, "x = 1", [], store.personalization_hint("u1")
    )
    assert "detailed" in prompt


def test_ui_serves_home_and_assets(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Code Mentor" in response.content

    asset_response = client.get("/static/styles.css")
    assert asset_response.status_code == 200
    assert b"--bg-primary" in asset_response.content

