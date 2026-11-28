import argparse
import json
from getpass import getpass

from app.core.codex_credentials import load_mcp_token, save_mcp_token
from app.core.credentials import valid_mcp_token


def main() -> None:
    parser = argparse.ArgumentParser(description="管理 Traceit 本地账号和 Codex 凭据")
    commands = parser.add_subparsers(dest="command", required=True)
    password_command = commands.add_parser("set-password")
    password_command.add_argument("username")
    password_command.add_argument("--demo", action="store_true")
    commands.add_parser("save-mcp-token")
    commands.add_parser("mcp-headers")
    args = parser.parse_args()

    if args.command == "mcp-headers":
        token = load_mcp_token()
        print(json.dumps({"Authorization": f"Bearer {token}"} if valid_mcp_token(token) else {}))
    elif args.command == "save-mcp-token":
        token = getpass("粘贴 Traceit MCP Token：").strip()
        try:
            save_mcp_token(token)
        except ValueError as error:
            parser.error(str(error))
        print("已将本机 Codex 的 Traceit Token 保存到 Windows 凭据管理器。")
    else:
        from app.configs.config import Settings
        from app.core.database.engine import Database
        from app.services.auth import set_password

        password = getpass(f"{args.username} 的新密码：")
        if password != getpass("再次输入新密码："):
            parser.error("两次输入的密码不一致。")
        database = Database(Settings(demo=args.demo))
        try:
            database.initialize()
            set_password(database, args.username, password)
        except ValueError as error:
            parser.error(str(error))
        finally:
            database.dispose()
        print(f"已更新 {args.username} 的密码。")


if __name__ == "__main__":
    main()
