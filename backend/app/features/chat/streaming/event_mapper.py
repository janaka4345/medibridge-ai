from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.features.chat.persistence.models import Message


def to_langchain_messages(db_messages: list[Message]) -> list[BaseMessage]:
    history: list[BaseMessage] = []
    for message in db_messages:
        if message.role == "user":
            history.append(HumanMessage(content=message.content))
        elif message.role == "assistant":
            history.append(AIMessage(content=message.content))
    return history


def extract_text_from_chunk(chunk: object) -> str:
    if isinstance(chunk, str):
        return chunk

    if isinstance(chunk, dict):
        if "messages" in chunk:
            messages = chunk["messages"]
            if messages:
                last = messages[-1]
                content = getattr(last, "content", None)
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    return "".join(
                        part.get("text", "")
                        for part in content
                        if isinstance(part, dict) and part.get("type") == "text"
                    )
        content = chunk.get("content")
        if isinstance(content, str):
            return content

    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return ""
