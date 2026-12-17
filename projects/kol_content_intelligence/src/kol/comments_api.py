"""Optional comment extension; no calls to providers or browsers in API handlers."""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from kol import comment_store

router = APIRouter(prefix="/v2/comments", tags=["Comment intelligence"])


class DispatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dispatch_id: str = Field(min_length=1, max_length=300)


class CollectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content_key: str = Field(pattern=r"^[a-f0-9]{64}$")


@router.get("/status")
def status():
    return comment_store.status()


@router.get("/profile")
def profile(
    creator_key: str | None = Query(default=None, max_length=1000),
    content_key: str | None = Query(default=None, pattern=r"^[a-f0-9]{64}$"),
):
    try:
        return comment_store.profile(creator_key, content_key)
    except ValueError:
        raise HTTPException(404, "Creator not found") from None


@router.post("/dispatch")
def dispatch(body: DispatchRequest):
    if not comment_store.enabled():
        return {"collection_ids": [], "enabled": False}
    return {"collection_ids": comment_store.dispatch(body.dispatch_id), "enabled": True}


@router.post("/collections")
def enqueue(body: CollectionRequest):
    if not comment_store.enabled():
        raise HTTPException(409, "Comment extension disabled")
    try:
        return {"collection_id": comment_store.enqueue(body.content_key)}
    except ValueError as exc:
        raise HTTPException(404 if str(exc) == "content_not_found" else 422, str(exc)) from None


@router.get("/collections/{collection_id}")
def progress(collection_id: str):
    result = comment_store.progress(collection_id)
    if result is None:
        raise HTTPException(404, "Comment collection not found")
    return result


@router.post("/jobs/{job_id}/retry")
def retry(job_id: str):
    if not comment_store.enabled():
        raise HTTPException(409, "Comment extension disabled")
    try:
        return {"job_id": comment_store.retry_job(job_id)}
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
