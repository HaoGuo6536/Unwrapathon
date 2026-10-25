"""Hub-only routes; GET is always network/model free."""

from typing import Literal

from fastapi import APIRouter, Query

from unwrapathon.comparison.contracts import ComparisonRequest


def comparison_router(jobs):
    router = APIRouter()

    @router.get("/comparisons/context")
    def context(dataset: str = Query(pattern=r"^[a-z0-9_]{1,64}$"),
                scope_kind: Literal["topic", "theme"] = "topic", scope_id: str = Query(max_length=200)):
        return jobs.context(dataset, scope_kind, scope_id)

    @router.post("/comparisons", status_code=202)
    def submit(request: ComparisonRequest):
        return jobs.submit(request)

    @router.get("/comparisons/{request_id}")
    def get(request_id: str):
        return jobs.get(request_id)

    @router.delete("/comparisons/{request_id}")
    def cancel(request_id: str):
        return jobs.cancel(request_id)

    return router
