import asyncio
import json

from httpx import ASGITransport, AsyncClient

from app.main import app


async def main() -> None:
    transport = ASGITransport(app=app)
    user = "00000000-0000-0000-0000-000000000001"
    async with AsyncClient(transport=transport, base_url="http://test", timeout=120) as client:
        response = await client.post(f"/api/v1/users/{user}/threads")
        thread = response.json()
        thread_id = thread["id"]
        body = {
            "messages": [
                {
                    "role": "user",
                    "parts": [{"type": "text", "text": "Say hi in 3 words"}],
                }
            ]
        }
        async with client.stream(
            "POST",
            f"/api/v1/users/{user}/threads/{thread_id}/chat",
            json=body,
        ) as stream_response:
            print("status", stream_response.status_code)
            print("header", stream_response.headers.get("x-vercel-ai-ui-message-stream"))
            chunks: list[str] = []
            deltas: list[str] = []
            async for line in stream_response.aiter_lines():
                if line.startswith("data:"):
                    payload = line[5:].strip()
                    chunks.append(payload)
                    if payload.startswith("{"):
                        data = json.loads(payload)
                        if data.get("type") == "text-delta":
                            deltas.append(data.get("delta", ""))
            print("events", len(chunks))
            print("deltas", deltas)
            print("text", "".join(deltas))
            print("done", chunks[-1] if chunks else None)


if __name__ == "__main__":
    asyncio.run(main())
