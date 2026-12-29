"""Source subscriptions and automatic person profiles; no network fetch happens in API."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from kol import automation, identity_links
from kol.db import connect
from kol.multimodal import Source

router = APIRouter(prefix="/v2/pipeline", tags=["Automation"])


class WatchState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class ClassifierSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classifier_backend: Literal["ollama", "trained"]
    trained_fallback: bool = True


@router.patch("/automation/watches/{watch_id}/classifier")
def set_classifier(watch_id: str, body: ClassifierSelection):
    result = automation.set_classifier(watch_id, body.model_dump())
    if result is None:
        raise HTTPException(404, "Watch not found")
    return result


class DispatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dispatch_id: str = Field(min_length=1, max_length=300)


@router.get("/automation/status")
def status():
    return {
        "collector": automation.collector_status(),
        "scheduler": automation.scheduler_status(),
        "identity_policy": identity_links.POLICY,
        "identity_approval": "automatic_association",
        "max_related_watches_per_seed": 3,
    }


@router.get("/automation/watches")
def watches():
    return automation.watches()


@router.post("/automation/watches")
def register(request: automation.WatchRequest):
    return automation.register(request)


@router.patch("/automation/watches/{watch_id}")
def toggle(watch_id: str, state: WatchState):
    result = automation.toggle(watch_id, state.enabled)
    if result is None:
        raise HTTPException(404, "Watch not found")
    return result


@router.get("/automation/tasks")
def tasks(limit: int = Query(default=50, ge=1, le=200)):
    return automation.tasks(limit)


@router.delete("/automation/watches/{watch_id}")
def remove(watch_id: str):
    result = automation.remove(watch_id)
    if result is None:
        raise HTTPException(404, "Watch not found")
    return result


@router.post("/automation/dispatch")
def dispatch(body: DispatchRequest):
    return {"task_ids": automation.schedule(body.dispatch_id)}


@router.get("/automation/tasks/{task_id}/progress")
def progress(task_id: str):
    result = automation.task_progress(task_id)
    if result is None:
        raise HTTPException(404, "Collection task not found")
    return result


@router.get("/identity/history")
def history(limit: int = Query(default=50, ge=1, le=200)):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM v2_identity_audit ORDER BY id DESC LIMIT %s",
            (limit,),
        ).fetchall()


def require_person(key):
    try:
        identity_links.person_accounts(key)
    except ValueError as exc:
        raise HTTPException(404, "Person not found") from exc


@router.get("/people")
def people(
    search: str = Query(default="", max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    hide_unfollowed: bool = False,
    source: Source | None = None,
):
    return identity_links.people(
        search, limit, offset, hide_unfollowed=hide_unfollowed, source=source
    )


@router.get("/people/{person_key}/profile")
def profile(
    person_key: str,
    since: datetime | None = None,
    until: datetime | None = None,
    taxonomy_version: str | None = None,
    model_version: str | None = None,
    node_id: str | None = None,
):
    if any(v is not None and v.tzinfo is None for v in (since, until)) or (
        since and until and since >= until
    ):
        raise HTTPException(422, "Use timezone-aware timestamps and since < until")
    require_person(person_key)
    return identity_links.profile(
        person_key,
        since=since,
        until=until,
        taxonomy_version=taxonomy_version,
        model_version=model_version,
        node_id=node_id,
    )


@router.get("/people/{person_key}/jobs")
def jobs(person_key: str, limit: int = Query(default=100, ge=1, le=1000)):
    require_person(person_key)
    return identity_links.jobs(person_key, limit)


@router.get("/people/{person_key}/contents/{content_key}")
def content(person_key: str, content_key: str):
    require_person(person_key)
    result = identity_links.content_detail(person_key, content_key)
    if result is None:
        raise HTTPException(404, "Content not found for this person")
    return result
