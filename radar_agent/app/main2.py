"""API entrypoint."""
import uvicorn

from .api import app, bind_assistant
from .main import build_assistant


def main() -> None:
    bind_assistant(build_assistant())
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
