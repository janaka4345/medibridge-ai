from app.modules.identity.application.ports import UserDeactivatedHook

_user_deactivated_hooks: list[UserDeactivatedHook] = []


def register_user_deactivated_hook(hook: UserDeactivatedHook) -> None:
    if hook not in _user_deactivated_hooks:
        _user_deactivated_hooks.append(hook)


def clear_user_deactivated_hooks() -> None:
    _user_deactivated_hooks.clear()


def get_user_deactivated_hooks() -> tuple[UserDeactivatedHook, ...]:
    return tuple(_user_deactivated_hooks)
