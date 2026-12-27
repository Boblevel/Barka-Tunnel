"""Client suggestions, with an administrator-controlled server-side switch."""
from datetime import datetime, timezone
import time
from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StrictBool, field_validator

from contextlib import contextmanager
from .db import connect, transaction
from .request_protection import panel_admin, panel_read
from .models import DeviceRequest
from .moderation import state as moderation_state
from .security import require_admin

router = APIRouter()


@router.delete("/v1/admin/announcements/{notice_id}", dependencies=[Depends(require_admin)])
def withdraw_announcement(notice_id: int):
    if not 0 < notice_id < 2**63:
        raise HTTPException(422, "Annonce invalide")
    with transaction() as cx:
        # Expire it in the same feed used by older clients. Keep the request id
        # until normal cleanup so a pending retry does not republish it.
        target = cx.execute("""SELECT poster_sha FROM app_announcements
                               WHERE id=? AND created>strftime('%s','now')-604800
                                 AND poster IS NOT NULL""", (notice_id,)).fetchone()
        cx.execute("""UPDATE app_announcements SET created=-strftime('%s','now'), poster=NULL
                      WHERE created>0 AND (id=? OR (poster IS NOT NULL AND poster_sha=?))""",
                   (notice_id, target[0] if target else None))
    return {"id": notice_id, "withdrawn": True}


class SeasonChoice(BaseModel):
    theme: Literal["off","christmas","ramadan"]


@router.get("/v1/season")
def current_season(response: Response):
    from .db import connect
    response.headers["Cache-Control"] = "no-store"
    cx = connect()
    try:
        row = cx.execute("SELECT value FROM admin_state WHERE key='home_season'").fetchone()
        return {"theme": row[0] if row and row[0] in ("christmas","ramadan") else "off"}
    finally:
        cx.close()


@router.put("/v1/admin/season", dependencies=[Depends(require_admin)])
def set_season(body: SeasonChoice):
    with transaction() as cx:
        cx.execute("INSERT INTO admin_state(key,value,updated_at) VALUES('home_season',?,?) "
                   "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at",
                   (body.theme,int(time.time())))
    return {"theme":body.theme}


class SuggestionRequest(DeviceRequest):
    request_id: UUID
    message: str = Field(min_length=3, max_length=2000)
    sender_name: str = Field(default="", max_length=80)

    @field_validator('message', 'sender_name', mode='before')
    @classmethod
    def trim_message(cls, value):
        return value.strip() if isinstance(value, str) else value


class SuggestionSwitch(BaseModel):
    enabled: StrictBool


def enabled_in(cx):
    row = cx.execute("SELECT value FROM admin_state WHERE key='suggestions_enabled'").fetchone()
    return row is None or row['value'] == '1'


def stamp(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


@router.get('/v1/suggestions/config')
def config(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    with transaction() as cx:
        return {'enabled': enabled_in(cx)}


@router.post('/v1/suggestions')
def submit(body: SuggestionRequest):
    now = int(time.time())
    with transaction() as cx:
        flags = moderation_state(cx, body.device_id)
        if flags['app_blocked'] or flags['suggestions_blocked']:
            raise HTTPException(403, 'Votre accès aux suggestions a été suspendu. Contact : barkatunnel@gmail.com')
        existing = cx.execute('SELECT * FROM suggestions WHERE device_id=? AND request_id=?',
                              (body.device_id, str(body.request_id))).fetchone()
        if existing:
            if existing['message'] != body.message or existing['sender_name'] != body.sender_name:
                raise HTTPException(409, 'Cet envoi existe déjà avec un autre contenu.')
            return {'success': True, 'id': existing['id']}
        if not enabled_in(cx):
            raise HTTPException(403, 'Les suggestions sont temporairement fermées.')
        if cx.execute('SELECT 1 FROM suggestions WHERE device_id=? AND created_at>? LIMIT 1',
                      (body.device_id, now - 60)).fetchone():
            raise HTTPException(429, 'Veuillez patienter une minute entre deux suggestions.')
        cursor = cx.execute('INSERT INTO suggestions(device_id,request_id,message,created_at,sender_name) VALUES(?,?,?,?,?)',
                            (body.device_id, str(body.request_id), body.message, now, body.sender_name))
        return {'success': True, 'id': cursor.lastrowid}


@contextmanager
def _panel_reader():
    cx = connect()
    try:
        cx.execute("PRAGMA query_only=ON")
        cx.execute("BEGIN")
        yield cx
    finally:
        cx.close()


@router.get('/v1/admin/suggestions', dependencies=[Depends(panel_admin)])
async def list_suggestions(response: Response, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    response.headers['Cache-Control'] = 'no-store'
    return await panel_read(_suggestion_page, limit, offset)


def _suggestion_page(limit, offset):
    with _panel_reader() as cx:
        rows = cx.execute("""SELECT s.id,s.device_id,s.message,s.created_at,s.read_at,s.sender_name,
                                   m.app_blocked,m.suggestions_blocked
                            FROM suggestions s LEFT JOIN device_moderation m ON m.device_id=s.device_id
                            ORDER BY s.id DESC LIMIT ? OFFSET ?""", (limit, offset)).fetchall()
        return {'enabled': enabled_in(cx), 'total': cx.execute('SELECT COUNT(*) FROM suggestions').fetchone()[0],
                'unread': unread_count(cx),
                'items': [dict(row, created_at=stamp(row['created_at']), app_blocked=bool(row['app_blocked']),
                               suggestions_blocked=bool(row['suggestions_blocked'])) for row in rows]}


@router.put('/v1/admin/suggestions/config', dependencies=[Depends(require_admin)])
def set_config(body: SuggestionSwitch):
    with transaction() as cx:
        cx.execute("INSERT INTO admin_state(key,value,updated_at) VALUES('suggestions_enabled',?,?) "
                   "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at",
                   ('1' if body.enabled else '0', int(time.time())))
    return {'enabled': body.enabled}


class SuggestionRead(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)


class SuggestionReset(BaseModel):
    confirmation: Literal['SUPPRIMER']


def unread_count(cx):
    return cx.execute('SELECT COUNT(*) FROM suggestions WHERE read_at IS NULL').fetchone()[0]


@router.get('/v1/admin/suggestions/unread', dependencies=[Depends(panel_admin)])
async def unread(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return await panel_read(_unread)


def _unread():
    with _panel_reader() as cx:
        return {'unread': unread_count(cx)}


@router.post('/v1/admin/suggestions/read', dependencies=[Depends(require_admin)])
def mark_read(body: SuggestionRead):
    with transaction() as cx:
        placeholders = ','.join('?' for _ in body.ids)
        cx.execute(f'UPDATE suggestions SET read_at=? WHERE read_at IS NULL AND id IN ({placeholders})',
                   (int(time.time()), *body.ids))
        return {'unread': unread_count(cx)}


@router.post('/v1/admin/suggestions/reset', dependencies=[Depends(require_admin)])
def reset(body: SuggestionReset):
    with transaction() as cx:
        deleted = cx.execute('DELETE FROM suggestions').rowcount
        # Keep AUTOINCREMENT: stale read requests must never mark future messages read.
        return {'deleted': deleted, 'unread': 0}


class ModerationChange(DeviceRequest):
    scope: Literal['app', 'suggestions']
    blocked: StrictBool


@router.post('/v1/moderation/status')
def moderation_status(body: DeviceRequest, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    with transaction() as cx:
        return moderation_state(cx, body.device_id)


@router.get('/v1/admin/moderation', dependencies=[Depends(panel_admin)])
async def moderation_list(response: Response, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    response.headers['Cache-Control'] = 'no-store'
    return await panel_read(_moderation_list, offset, limit)


def _moderation_list(offset, limit):
    with _panel_reader() as cx:
        rows = cx.execute('SELECT m.*, (SELECT s.sender_name FROM suggestions s WHERE s.device_id=m.device_id ORDER BY s.id DESC LIMIT 1) AS sender_name FROM device_moderation m WHERE app_blocked=1 OR suggestions_blocked=1 ORDER BY updated_at DESC,device_id LIMIT ? OFFSET ?', (limit, offset)).fetchall()
        return {'items': [dict(row) for row in rows]}


@router.put('/v1/admin/moderation', dependencies=[Depends(require_admin)])
def moderation_change(body: ModerationChange):
    with transaction() as cx:
        if not cx.execute('SELECT 1 FROM suggestions WHERE device_id=? UNION SELECT 1 FROM device_moderation WHERE device_id=?', (body.device_id, body.device_id)).fetchone():
            raise HTTPException(404, 'Auteur de suggestion introuvable.')
        before = moderation_state(cx, body.device_id)
        after = dict(before)
        after[body.scope + '_blocked'] = body.blocked
        cx.execute('INSERT INTO device_moderation(device_id,app_blocked,suggestions_blocked,updated_at) VALUES(?,?,?,?) ON CONFLICT(device_id) DO UPDATE SET app_blocked=excluded.app_blocked,suggestions_blocked=excluded.suggestions_blocked,updated_at=excluded.updated_at',
                   (body.device_id, int(after['app_blocked']), int(after['suggestions_blocked']), int(time.time())))
        if before['app_blocked'] != after['app_blocked']:
            cx.execute('UPDATE devices SET access_revision=access_revision+1 WHERE device_id=?', (body.device_id,))
        return after
