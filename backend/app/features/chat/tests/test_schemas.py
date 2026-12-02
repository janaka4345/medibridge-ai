from app.features.chat.schemas import ChatRequest, UIMessage, UIMessagePart
from app.features.chat.streaming.message_parsing import extract_latest_user_text


def test_extract_latest_user_text_from_parts() -> None:
    messages = [
        UIMessage(role="assistant", parts=[UIMessagePart(type="text", text="Hi")]),
        UIMessage(role="user", parts=[UIMessagePart(type="text", text="Hello world")]),
    ]
    assert extract_latest_user_text(messages) == "Hello world"


def test_extract_latest_user_text_from_content_fallback() -> None:
    messages = [UIMessage(role="user", content="Legacy content")]
    assert extract_latest_user_text(messages) == "Legacy content"


def test_chat_request_validates_messages() -> None:
    body = ChatRequest(
        messages=[UIMessage(role="user", parts=[UIMessagePart(type="text", text="Hi")])]
    )
    assert body.messages[0].role == "user"
