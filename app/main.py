import argparse

import uvicorn

from app.app_factory import register_app
from app.configs.config import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Traceit 缺陷工单系统")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--demo", action="store_true", help="加载示例项目、用户和缺陷")
    args = parser.parse_args()
    uvicorn.run(register_app(Settings(demo=args.demo)), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
else:
    application = register_app()
