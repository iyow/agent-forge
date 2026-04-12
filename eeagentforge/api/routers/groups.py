# eeagentforge/api/routers/groups.py
"""REST API routes for multi-agent group chat."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from eeagentforge.api.schemas import (
    CreateGroupRequest,
    CreateGroupMemberRequest,
    GroupChatMessage,
    UpdateGroupRequest,
    UpdateMemberRequest,
)
from eeagentforge.factory import registry
from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    ReceiveStrategy,
    VisibilityStrategy,
)
from eeagentforge.groupchat.orchestrator import GroupChatOrchestrator
from eeagentforge.groupchat.store import GroupChatStore

router = APIRouter(prefix="/groups", tags=["groups"])

_store: GroupChatStore | None = None
_orchestrator: GroupChatOrchestrator | None = None


async def _get_store() -> GroupChatStore:
    global _store
    if _store is None:
        _store = GroupChatStore(".checkpoints/groups.db")
        await _store.initialize()
    return _store


async def _get_orchestrator() -> GroupChatOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        store = await _get_store()
        _orchestrator = GroupChatOrchestrator(store)
    return _orchestrator


def _validate_agents(agent_ids: list[str]) -> None:
    for aid in agent_ids:
        try:
            registry.get(aid)
        except KeyError:
            raise HTTPException(404, f"Agent '{aid}' not registered")


def _validate_cycle(members: list[GroupMember]) -> None:
    """Topological sort to detect dependency cycles."""
    ids = {m.agent_id for m in members}
    in_degree = {m.agent_id: 0 for m in members}
    for m in members:
        for dep in m.depends_on:
            if dep in ids:
                in_degree[m.agent_id] += 1

    queue = [aid for aid, deg in in_degree.items() if deg == 0]
    visited = 0
    while queue:
        node = queue.pop(0)
        visited += 1
        for m in members:
            if node in m.depends_on and m.agent_id in ids:
                in_degree[m.agent_id] -= 1
                if in_degree[m.agent_id] == 0:
                    queue.append(m.agent_id)

    if visited < len(ids):
        raise HTTPException(400, "Circular dependency detected in depends_on")


@router.post("/", status_code=201)
async def create_group(req: CreateGroupRequest):
    _validate_agents([m.agent_id for m in req.members])

    members = [
        GroupMember(
            agent_id=m.agent_id,
            receive_strategy=ReceiveStrategy(m.receive_strategy),
            visibility=VisibilityStrategy(m.visibility),
            keywords=m.keywords,
            priority=m.priority,
            depends_on=m.depends_on,
        )
        for m in req.members
    ]
    _validate_cycle(members)

    gc = GroupChat(
        group_id=str(uuid.uuid4()),
        name=req.name,
        members=members,
        dispatch_mode=req.dispatch_mode,
        max_rounds=req.max_rounds,
        max_agent_depth=req.max_agent_depth,
        created_at=datetime.now(timezone.utc),
    )
    store = await _get_store()
    await store.create_group(gc)
    return gc.model_dump(mode="json")


@router.get("/")
async def list_groups():
    store = await _get_store()
    groups = await store.list_groups()
    return [g.model_dump(mode="json") for g in groups]


@router.get("/{group_id}")
async def get_group(group_id: str):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    return gc.model_dump(mode="json")


@router.delete("/{group_id}")
async def delete_group(group_id: str):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    await store.delete_group(group_id)
    orchestrator = await _get_orchestrator()
    orchestrator.invalidate_group(group_id)
    return {"status": "deleted"}


@router.put("/{group_id}")
async def update_group(group_id: str, req: UpdateGroupRequest):
    """Update group-level configuration. Only provided (non-None) fields are applied."""
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")

    # Validate dispatch_mode if provided
    valid_modes = {"parallel", "serial", "dependency"}
    if req.dispatch_mode is not None and req.dispatch_mode not in valid_modes:
        raise HTTPException(422, f"Invalid dispatch_mode: '{req.dispatch_mode}'")

    kwargs = {k: v for k, v in req.model_dump().items() if v is not None}
    if not kwargs:
        raise HTTPException(400, "No fields to update")

    await store.update_group(group_id, **kwargs)

    # Invalidate orchestrator cache so next chat picks up new config
    orchestrator = await _get_orchestrator()
    orchestrator.invalidate_group(group_id)

    # Return refreshed group
    updated = await store.get_group(group_id)
    return updated.model_dump(mode="json")


@router.post("/{group_id}/members")
async def add_member(group_id: str, member: CreateGroupMemberRequest):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    _validate_agents([member.agent_id])
    gm = GroupMember(
        agent_id=member.agent_id,
        receive_strategy=ReceiveStrategy(member.receive_strategy),
        visibility=VisibilityStrategy(member.visibility),
        keywords=member.keywords,
        priority=member.priority,
        depends_on=member.depends_on,
    )
    await store.add_member(group_id, gm)
    return {"status": "added"}


@router.put("/{group_id}/members/{agent_id}")
async def update_member(group_id: str, agent_id: str, req: UpdateMemberRequest):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    kwargs = {k: v for k, v in req.model_dump().items() if v is not None}
    # Convert enum strings to their values for SQLite storage
    if "receive_strategy" in kwargs:
        kwargs["receive_strategy"] = ReceiveStrategy(kwargs["receive_strategy"]).value
    if "visibility" in kwargs:
        kwargs["visibility"] = VisibilityStrategy(kwargs["visibility"]).value
    # depends_on is stored as JSON string in SQLite
    if "depends_on" in kwargs:
        import json as _json
        kwargs["depends_on"] = _json.dumps(kwargs["depends_on"])
    await store.update_member(group_id, agent_id, **kwargs)
    return {"status": "updated"}


@router.delete("/{group_id}/members/{agent_id}")
async def remove_member(group_id: str, agent_id: str):
    store = await _get_store()
    await store.remove_member(group_id, agent_id)
    orchestrator = await _get_orchestrator()
    orchestrator.invalidate_runtime(group_id, agent_id)
    return {"status": "removed"}


@router.post("/{group_id}/chat")
async def group_chat(group_id: str, req: GroupChatMessage):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")

    orchestrator = await _get_orchestrator()

    async def event_generator():
        async for event in orchestrator.handle_message(
            group_id, req.message, req.user_id
        ):
            yield f"event: {event['event']}\ndata: {json.dumps(event)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{group_id}/messages")
async def get_messages(group_id: str, limit: int = 200):
    store = await _get_store()
    msgs = await store.get_messages(group_id, limit=limit)
    return [m.model_dump(mode="json") for m in msgs]
