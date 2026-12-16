import logging
import secrets
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from pipeline.config import Settings, get_settings
from pipeline.photo_check import ClaudePhotoChecker, PhotoChecker
from pipeline.schemas import StatusOut, SubmissionIn, SubmissionOut
from pipeline.store import Store
from pipeline.worker import Worker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bearer = HTTPBearer(auto_error=False)


def require_api_key(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> None:
    expected = request.app.state.settings.ai_pipeline_api_key.get_secret_value()
    given = credentials.credentials if credentials else ""
    if not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(401, "Invalid API key", headers={"WWW-Authenticate": "Bearer"})


def create_app(settings: Settings | None = None, checker: PhotoChecker | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        config = settings or get_settings()
        photo_checker = checker
        if photo_checker is None and config.anthropic_api_key.get_secret_value():
            photo_checker = ClaudePhotoChecker(config)
        if photo_checker is None:
            logger.warning("ANTHROPIC_API_KEY is not set. Every listing goes to a person.")
        store = Store(config.database_url)
        worker = Worker(store, photo_checker, config)
        app.state.settings, app.state.store, app.state.worker = config, store, worker
        worker.start()
        yield
        worker.stop()
        store.close()

    app = FastAPI(title="SecondServe AI pipeline", lifespan=lifespan)

    @app.get("/health")
    def health(request: Request) -> dict[str, str]:
        request.app.state.store.ping()
        return {"status": "ok"}

    @app.post("/submissions", status_code=202, dependencies=[Depends(require_api_key)])
    def submit(data: SubmissionIn, request: Request) -> SubmissionOut:
        submission = request.app.state.store.add(data)
        request.app.state.worker.wake()
        return SubmissionOut(submission_id=submission.id, status=submission.status)

    @app.get("/submissions/{submission_id}", dependencies=[Depends(require_api_key)])
    def get_status(submission_id: uuid.UUID, request: Request) -> StatusOut:
        submission = request.app.state.store.get(submission_id)
        if submission is None:
            raise HTTPException(404, "Unknown submission")
        return StatusOut(status=submission.status, reason=submission.reason)

    return app


app = create_app()
