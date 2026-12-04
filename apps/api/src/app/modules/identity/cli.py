import argparse
import asyncio

from app.modules.identity.domain.models import Role
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.shared.db.session import get_async_sessionmaker


async def _grant_role(clerk_user_id: str, role: Role, reason: str) -> None:
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        repo = IdentityRepository(session)
        user = await repo.get_or_provision_user(clerk_user_id)
        if user.role == role:
            print(f"User {user.id} ({clerk_user_id}) already holds role '{role.value}'.")
            return
        updated, audit = await repo.assign_role(
            actor_user_id=None,
            target_user_id=user.id,
            new_role=role,
            reason=reason,
        )
        print(
            f"Updated user {updated.id} ({clerk_user_id}): "
            f"{audit.previous_role.value} -> {audit.new_role.value} (audit={audit.id})"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="MediBridge identity management CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    grant_parser = subparsers.add_parser(
        "grant-role", help="Idempotently provision a user and grant/revoke a role"
    )
    grant_parser.add_argument("--clerk-user-id", required=True)
    grant_parser.add_argument("--role", required=True, choices=[r.value for r in Role])
    grant_parser.add_argument("--reason", default="CLI role bootstrap")

    args = parser.parse_args()
    if args.command == "grant-role":
        asyncio.run(_grant_role(args.clerk_user_id, Role(args.role), args.reason))


if __name__ == "__main__":
    main()
