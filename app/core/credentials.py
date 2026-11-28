import hashlib
import hmac
import re
import secrets


SESSION_COOKIE = "traceit_session"
SESSION_LIFETIME_SECONDS = 12 * 60 * 60
MCP_TOKEN_LIFETIME_DAYS = 90
USERNAME_PATTERN = r"[a-z0-9][a-z0-9_.-]{0,15}"
_SESSION_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")
_MCP_TOKEN_FORMAT = re.compile(r"trc_[A-Za-z0-9_-]{43}")
_PASSWORD_ROUNDS = 600_000
_DUMMY_PASSWORD_HASH = "0" * 32 + "$" + "0" * 64


def normalize_username(value: str) -> str | None:
    username = value.strip().lower()
    return username if re.fullmatch(USERNAME_PATTERN, username) else None


def _password_digest(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8", "surrogatepass"), salt, _PASSWORD_ROUNDS).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_password_digest(password, salt)}"


def verify_password(password: str, stored: str | None) -> bool:
    salt, expected = (stored or _DUMMY_PASSWORD_HASH).split("$")
    matches = hmac.compare_digest(_password_digest(password, bytes.fromhex(salt)), expected)
    return stored is not None and matches


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def valid_session(token: str | None) -> bool:
    return isinstance(token, str) and _SESSION_FORMAT.fullmatch(token) is not None


def valid_mcp_token(token: str | None) -> bool:
    return isinstance(token, str) and _MCP_TOKEN_FORMAT.fullmatch(token) is not None
