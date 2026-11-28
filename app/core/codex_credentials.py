import os
import sys

from app.configs.config import ROOT_DIR
from app.core.credentials import valid_mcp_token


_TOKEN_ENV = "TRACEIT_MCP_TOKEN"
_WINDOWS_TARGET = f"Traceit MCP/{ROOT_DIR.as_posix().lower()}"


def load_mcp_token() -> str | None:
    token = os.environ.get(_TOKEN_ENV)
    if token is not None or sys.platform != "win32":
        return token

    import win32cred
    from pywintypes import error
    from winerror import ERROR_NOT_FOUND

    try:
        credential = win32cred.CredRead(_WINDOWS_TARGET, win32cred.CRED_TYPE_GENERIC, 0)
    except error as exc:
        if exc.winerror == ERROR_NOT_FOUND:
            return None
        raise
    return credential["CredentialBlob"].decode("utf-16-le")


def save_mcp_token(token: str) -> None:
    if not valid_mcp_token(token):
        raise ValueError("Token 格式不正确。")
    if sys.platform != "win32":
        raise ValueError(f"请通过 {_TOKEN_ENV} 环境变量向 Codex 提供 Token。")

    import win32cred

    win32cred.CredWrite({
        "Type": win32cred.CRED_TYPE_GENERIC,
        "TargetName": _WINDOWS_TARGET,
        "CredentialBlob": token,
        "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
    }, 0)
