"""API v1 router.

Phase 6 mounts authentication, organization profile, leads, notes, activity,
follow-ups, automations and metadata under ``/api/v1``. Analytics and AI remain
reserved for later phases.
"""

from fastapi import APIRouter

from app.api.routes import (
    activity,
    ai,
    analytics,
    auth,
    automations,
    dashboard,
    demo,
    follow_ups,
    internal,
    leads,
    meta,
    notes,
    organizations,
    public,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(leads.router)
api_router.include_router(notes.router)
api_router.include_router(activity.router)
api_router.include_router(follow_ups.router)
api_router.include_router(automations.router)
api_router.include_router(meta.router)
api_router.include_router(dashboard.router)
api_router.include_router(analytics.router)
api_router.include_router(ai.router)
api_router.include_router(public.router)
api_router.include_router(demo.router)
api_router.include_router(internal.router)

__all__ = ["api_router"]
