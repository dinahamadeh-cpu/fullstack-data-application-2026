from pathlib import Path
from starlette.requests import Request
from fastapi.templating import Jinja2Templates

from app.api_client import ApiError, api_client

BASE_DIR = Path(__file__).parent


def _user_context(request: Request) -> dict[str, str | None]:
    role = None
    token = request.cookies.get("access_token")
    if token:
        try:
            user = api_client.get_me(token)
        except ApiError as exc:
            if exc.status_code != 401:
                raise
        else:
            role = user.get("role")
    return {"user_role": role}


templates = Jinja2Templates(
    directory=BASE_DIR / "templates",
    context_processors=[_user_context],
)