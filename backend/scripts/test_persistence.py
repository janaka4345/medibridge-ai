import asyncio

from httpx import ASGITransport, AsyncClient

from app.main import app


async def main() -> None:
    user = "00000000-0000-0000-0000-000000000001"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        threads = (await client.get(f"/api/v1/users/{user}/threads")).json()
        print("threads", len(threads))
        if threads:
            messages = (
                await client.get(f"/api/v1/users/{user}/threads/{threads[0]['id']}/messages")
            ).json()
            print("messages", len(messages))
            if messages:
                print("last", messages[-1]["role"], messages[-1]["content"][:80])


if __name__ == "__main__":
    asyncio.run(main())
