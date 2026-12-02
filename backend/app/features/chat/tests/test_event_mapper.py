from app.features.chat.streaming.event_mapper import (
    extract_text_from_chunk,
    to_langchain_messages,
)


class _Msg:
    def __init__(self, role: str, content: str) -> None:
        self.role = role
        self.content = content


def test_to_langchain_messages_maps_roles() -> None:
    messages = [_Msg("user", "Hi"), _Msg("assistant", "Hello")]
    lc_messages = to_langchain_messages(messages)  # type: ignore[arg-type]
    assert len(lc_messages) == 2
    assert lc_messages[0].content == "Hi"
    assert lc_messages[1].content == "Hello"


def test_extract_text_from_string_chunk() -> None:
    assert extract_text_from_chunk("plain") == "plain"


def test_extract_text_from_object_chunk() -> None:
    chunk = type("Chunk", (), {"content": "token"})()
    assert extract_text_from_chunk(chunk) == "token"
