from app.features.deep_research.schemas import UIMessage


def extract_latest_user_text(messages: list[UIMessage]) -> str | None:
    for message in reversed(messages):
        if message.role != "user":
            continue
        text_parts = [
            part.text for part in message.parts if part.type == "text" and part.text
        ]
        if text_parts:
            return "".join(text_parts)
        if message.content and message.content.strip():
            return message.content
    return None
