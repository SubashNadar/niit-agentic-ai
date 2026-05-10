import pytest
from unittest.mock import patch

from app.services.cloud_model import (
    get_cloud_explanation
)

from app.services.local_model import (
    get_local_explanation
)


# ---------------- CLOUD MODEL ---------------- #

@pytest.mark.unit
@patch("app.services.cloud_model.client.models.generate_content")
def test_cloud_explanation(mock_generate):

    mock_generate.return_value.text = (
        "Recursion is when a function calls itself."
    )

    result = get_cloud_explanation(
        "Recursion",
        "beginner"
    )

    assert isinstance(result, str)

    assert "Recursion" in result


# ---------------- LOCAL MODEL ---------------- #

@pytest.mark.unit
@patch("app.services.local_model.ollama.chat")
def test_local_explanation(mock_chat):

    mock_chat.return_value = {
        "message": {
            "content": "Fun recursion explanation"
        }
    }

    result = get_local_explanation(
        "Recursion"
    )

    assert isinstance(result, str)

    assert "recursion" in result.lower()