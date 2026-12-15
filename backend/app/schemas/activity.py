"""Activity schemas.

The database stores flat actor columns; the API exposes the nested actor object
from the approved contract. ``metadata`` is aliased because SQLAlchemy reserves
that attribute name on declarative classes.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AliasChoices, Field, model_validator

from app.models.enums import ActivityType, ActorType
from app.schemas.common import BaseSchema


class ActivityActor(BaseSchema):
    type: ActorType
    user_id: UUID | None = None
    label: str = Field(min_length=1, max_length=120)


class ActivityRead(BaseSchema):
    id: UUID
    lead_id: UUID | None = None
    actor: ActivityActor
    type: ActivityType
    summary: str = Field(max_length=255)
    metadata: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("metadata_", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime


class ActivityCreate(BaseSchema):
    lead_id: UUID | None = None
    actor_type: ActorType
    actor_user_id: UUID | None = None
    actor_label: str | None = Field(default=None, max_length=120)
    type: ActivityType
    summary: str = Field(min_length=1, max_length=255)
    metadata: dict[str, Any] | None = None

    @model_validator(mode="after")
    def actor_identity_is_consistent(self) -> ActivityCreate:
        if self.actor_type is ActorType.USER and self.actor_user_id is None:
            raise ValueError("A user activity requires actor_user_id.")
        if self.actor_type is not ActorType.USER and self.actor_user_id is not None:
            raise ValueError("Only a user activity may set actor_user_id.")
        if self.actor_user_id is None and not self.actor_label:
            raise ValueError("Provide actor_label when there is no user id.")
        return self


class ActivityListItem(ActivityRead):
    pass
