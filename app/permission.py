from .dependencies import require_role


def required_role(min_role: str):
    return require_role(min_role)
