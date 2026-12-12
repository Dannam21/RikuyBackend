"""Comunidad Rikuy: publicaciones, comentarios, me gusta, avisos municipales, cifras e impacto.

Nunca se expone el uid, el correo ni la ubicación de las personas: solo su alias (display_name).
"""

import time
from datetime import date
from uuid import uuid4

from app.core.errors import api_error
from app.infrastructure.firestore.repository import Document, Reader, Repository, Transaction
from app.modules.common import utc_now
from app.modules.community.moderation import Moderator, decide
from app.modules.community.schemas import (
    CommentInput, ImpactInput, JoinInput, NoticeInput, PostInput, ReviewInput,
)
from app.modules.guidance.stats import is_known_district

POSTS = "community_posts"
COMMENTS = "community_comments"
NOTICES = "community_notices"
STATS = "community_stats"
MEMBERS = "community_members"
MAX_POSTS_PER_DAY = 10
MAX_COMMENTS_PER_DAY = 30
MAX_IMPACT_PER_DAY = 40
SMALL_CELL = 5
MODERATORS = {"municipal", "admin"}
STAT_FIELDS = ("members", "posts", "homes_with_clean_room", "criaderos_eliminados")


def newest_first_id() -> str:
    """32 hex que, ordenados de menor a mayor, van del más nuevo al más antiguo."""
    inverted = (2**64 - 1) - (time.time_ns() // 1000)
    return f"{inverted:016x}{uuid4().hex[:16]}"


def today() -> str:
    return utc_now().date().isoformat()


def check_ubigeo(ubigeo: str | None) -> None:
    if ubigeo is not None and not is_known_district(ubigeo):
        raise api_error(422, "invalid_ubigeo")


async def profile_of(reader: Reader, uid: str) -> Document:
    profile = await reader.get(f"users/{uid}")
    if profile is None:
        raise api_error(404, "profile_not_found")
    return profile


def bump(transaction: Transaction, stats: dict[str, Document], keys: list[str], field: str, delta: int) -> None:
    now = utc_now()
    for key in keys:
        doc = stats[key]
        doc[field] = max(0, int(doc.get(field) or 0) + delta)
        doc["updated_at"] = now
        transaction.set(f"{STATS}/{key}", doc)


async def read_stats(reader: Reader, keys: list[str]) -> dict[str, Document]:
    result = {}
    for key in keys:
        result[key] = await reader.get(f"{STATS}/{key}") or {field: 0 for field in STAT_FIELDS}
    return result


def stat_keys(ubigeo: str | None) -> list[str]:
    return ["global", ubigeo] if ubigeo else ["global"]


class CommunityService:
    def __init__(self, repository: Repository, uid: str, moderator: Moderator | None = None) -> None:
        self.repository = repository
        self.uid = uid
        self.moderator = moderator

    # ---------- Publicaciones ----------
    def _post_view(self, post: Document, liked: bool) -> Document:
        return {
            **{k: post.get(k) for k in ("id", "kind", "title", "text", "author_alias", "created_at", "status")},
            "likes": int(post.get("likes") or 0),
            "comments": int(post.get("comments") or 0),
            "flags": list(post.get("flags") or []),
            "liked_by_me": liked,
            "mine": post.get("author_uid") == self.uid,
        }

    async def _liked(self, post_id: str) -> bool:
        return await self.repository.get(f"{POSTS}/{post_id}/likes/{self.uid}") is not None

    async def list_posts(self, kind: str, ubigeo: str | None, limit: int, cursor: str | None) -> Document:
        check_ubigeo(ubigeo)
        filters = {"status": "published", "kind": kind}
        if ubigeo:
            filters["ubigeo"] = ubigeo
        rows = await self.repository.list(POSTS, filters, limit + 1, cursor)
        next_cursor = rows[limit - 1]["id"] if len(rows) > limit else None
        rows = rows[:limit]
        if cursor is None:
            own = await self.repository.list(POSTS, {"author_uid": self.uid, "kind": kind}, 20, None)
            rows = [p for p in own if p["status"] != "published"] + rows
        items = [self._post_view(p, await self._liked(p["id"])) for p in rows]
        return {"items": items, "next_cursor": next_cursor}

    async def _check_daily(self, path: str, maximum: int) -> None:
        recent = await self.repository.list(path, {"author_uid": self.uid, "day": today()}, maximum + 1, None)
        if len(recent) >= maximum:
            raise api_error(429, "rate_limited")

    async def _moderate(self, text: str) -> tuple[str, list[str], str | None]:
        try:
            return await decide(self.moderator, text)
        except ValueError:
            raise api_error(422, "content_not_allowed") from None

    async def create_post(self, body: PostInput) -> Document:
        check_ubigeo(body.ubigeo)
        profile = await profile_of(self.repository, self.uid)
        await self._check_daily(POSTS, MAX_POSTS_PER_DAY)
        status, flags, reason = await self._moderate(f"{body.title or ''}\n{body.text}")
        now = utc_now()
        post_id = newest_first_id()
        post = {
            "id": post_id, "kind": body.kind, "title": body.title, "text": body.text, "ubigeo": body.ubigeo,
            "author_uid": self.uid, "author_alias": profile["display_name"], "created_at": now, "day": today(),
            "likes": 0, "comments": 0, "flags": flags, "status": status, "ai_reason": reason,
        }

        async def create(transaction: Transaction) -> Document:
            stats = await read_stats(transaction, stat_keys(body.ubigeo)) if status == "published" else {}
            transaction.set(f"{POSTS}/{post_id}", post)
            if status == "published":
                bump(transaction, stats, stat_keys(body.ubigeo), "posts", 1)
            return post

        created = await self.repository.atomic(create)
        return self._post_view(created, False)

    async def toggle_like(self, post_id: str) -> Document:
        async def toggle(transaction: Transaction) -> Document:
            post = await transaction.get(f"{POSTS}/{post_id}")
            if post is None or post["status"] != "published":
                raise api_error(404, "post_not_found")
            like_path = f"{POSTS}/{post_id}/likes/{self.uid}"
            liked = await transaction.get(like_path) is not None
            post["likes"] = max(0, int(post.get("likes") or 0) + (-1 if liked else 1))
            if liked:
                transaction.delete(like_path)
            else:
                transaction.set(like_path, {"created_at": utc_now()})
            transaction.set(f"{POSTS}/{post_id}", post)
            return {"likes": post["likes"], "liked": not liked}

        return await self.repository.atomic(toggle)

    async def delete_post(self, post_id: str) -> None:
        async def delete(transaction: Transaction) -> None:
            post = await transaction.get(f"{POSTS}/{post_id}")
            if post is None:
                raise api_error(404, "post_not_found")
            if post["author_uid"] != self.uid:
                raise api_error(403, "not_author")
            stats = await read_stats(transaction, stat_keys(post.get("ubigeo"))) if post["status"] == "published" else {}
            transaction.delete(f"{POSTS}/{post_id}")
            if post["status"] == "published":
                bump(transaction, stats, stat_keys(post.get("ubigeo")), "posts", -1)

        await self.repository.atomic(delete)

    # ---------- Comentarios ----------
    def _comment_view(self, c: Document) -> Document:
        return {
            **{k: c.get(k) for k in ("id", "post_id", "text", "author_alias", "created_at", "status")},
            "flags": list(c.get("flags") or []),
            "mine": c.get("author_uid") == self.uid,
        }

    async def list_comments(self, post_id: str) -> list[Document]:
        post = await self.repository.get(f"{POSTS}/{post_id}")
        if post is None or (post["status"] != "published" and post["author_uid"] != self.uid):
            raise api_error(404, "post_not_found")
        rows = await self.repository.list(COMMENTS, {"post_id": post_id, "status": "published"}, 50, None)
        own = await self.repository.list(COMMENTS, {"post_id": post_id, "author_uid": self.uid}, 20, None)
        rows += [c for c in own if c["status"] != "published"]
        rows.sort(key=lambda c: c["created_at"])
        return [self._comment_view(c) for c in rows]

    async def create_comment(self, post_id: str, body: CommentInput) -> Document:
        profile = await profile_of(self.repository, self.uid)
        post = await self.repository.get(f"{POSTS}/{post_id}")
        if post is None or post["status"] != "published":
            raise api_error(404, "post_not_found")
        await self._check_daily(COMMENTS, MAX_COMMENTS_PER_DAY)
        status, flags, reason = await self._moderate(body.text)
        comment_id = newest_first_id()
        comment = {
            "id": comment_id, "post_id": post_id, "ubigeo": post.get("ubigeo"), "text": body.text,
            "author_uid": self.uid, "author_alias": profile["display_name"], "created_at": utc_now(),
            "day": today(), "flags": flags, "status": status, "ai_reason": reason,
        }

        async def create(transaction: Transaction) -> Document:
            current = await transaction.get(f"{POSTS}/{post_id}")
            if current is None:
                raise api_error(404, "post_not_found")
            transaction.set(f"{COMMENTS}/{comment_id}", comment)
            if status == "published":
                current["comments"] = int(current.get("comments") or 0) + 1
                transaction.set(f"{POSTS}/{post_id}", current)
            return comment

        return self._comment_view(await self.repository.atomic(create))

    async def delete_comment(self, comment_id: str) -> None:
        async def delete(transaction: Transaction) -> None:
            comment = await transaction.get(f"{COMMENTS}/{comment_id}")
            if comment is None:
                raise api_error(404, "comment_not_found")
            if comment["author_uid"] != self.uid:
                raise api_error(403, "not_author")
            post = await transaction.get(f"{POSTS}/{comment['post_id']}")
            transaction.delete(f"{COMMENTS}/{comment_id}")
            if post is not None and comment["status"] == "published":
                post["comments"] = max(0, int(post.get("comments") or 0) - 1)
                transaction.set(f"{POSTS}/{comment['post_id']}", post)

        await self.repository.atomic(delete)

    # ---------- Moderación por autoridades ----------
    async def _moderator_profile(self) -> Document:
        profile = await profile_of(self.repository, self.uid)
        if profile.get("role") not in MODERATORS:
            raise api_error(403, "forbidden_role")
        return profile

    @staticmethod
    def _scope(profile: Document, ubigeo: str | None) -> str | None:
        """Distrito que puede moderar: el municipal, solo el suyo; el admin, el que pida o todos."""
        if profile.get("role") == "admin":
            return ubigeo
        own = profile.get("municipal_ubigeo")
        if not own or (ubigeo and ubigeo != own):
            raise api_error(403, "forbidden_district")
        return own

    async def membership(self) -> Document:
        profile = await self.repository.get(f"users/{self.uid}") or {}
        member = await self.repository.get(f"{MEMBERS}/{self.uid}") is not None
        role = profile.get("role", "resident")
        return {
            "member": member, "role": role, "can_moderate": role in MODERATORS,
            "moderation_ubigeo": profile.get("municipal_ubigeo") if role == "municipal" else None,
        }

    async def queue(self, ubigeo: str | None) -> Document:
        check_ubigeo(ubigeo)
        scope = self._scope(await self._moderator_profile(), ubigeo)
        filters = {"status": "pending", **({"ubigeo": scope} if scope else {})}
        posts = await self.repository.list(POSTS, filters, 50, None)
        comments = await self.repository.list(COMMENTS, filters, 50, None)
        items = [
            {"id": p["id"], "type": "post", "kind": p["kind"], "title": p.get("title"), "text": p["text"],
             "author_alias": p["author_alias"], "created_at": p["created_at"], "flags": p.get("flags") or [],
             "ubigeo": p.get("ubigeo"), "ai_reason": p.get("ai_reason")}
            for p in posts
        ] + [
            {"id": c["id"], "type": "comment", "kind": None, "title": None, "text": c["text"],
             "author_alias": c["author_alias"], "created_at": c["created_at"], "flags": c.get("flags") or [],
             "ubigeo": c.get("ubigeo"), "ai_reason": c.get("ai_reason")}
            for c in comments
        ]
        items.sort(key=lambda i: i["created_at"])
        return {"items": items}

    async def review(self, item_type: str, item_id: str, body: ReviewInput) -> None:
        profile = await self._moderator_profile()
        collection = POSTS if item_type == "post" else COMMENTS
        new_status = "published" if body.decision == "approve" else "rejected"

        async def review(transaction: Transaction) -> None:
            item = await transaction.get(f"{collection}/{item_id}")
            if item is None or item["status"] != "pending":
                raise api_error(404, "item_not_found")
            if profile.get("role") != "admin" and item.get("ubigeo") != profile.get("municipal_ubigeo"):
                raise api_error(403, "forbidden_district")
            parent = None
            stats = {}
            if new_status == "published":
                if item_type == "comment":
                    parent = await transaction.get(f"{POSTS}/{item['post_id']}")
                else:
                    stats = await read_stats(transaction, stat_keys(item.get("ubigeo")))
            item.update(status=new_status, reviewed_at=utc_now(), reviewed_by_role=profile.get("role"))
            transaction.set(f"{collection}/{item_id}", item)
            if parent is not None:
                parent["comments"] = int(parent.get("comments") or 0) + 1
                transaction.set(f"{POSTS}/{item['post_id']}", parent)
            if stats:
                bump(transaction, stats, stat_keys(item.get("ubigeo")), "posts", 1)

        await self.repository.atomic(review)

    # ---------- Avisos municipales ----------
    async def list_notices(self, ubigeo: str) -> list[Document]:
        check_ubigeo(ubigeo)
        rows = await self.repository.list(NOTICES, {"ubigeo": ubigeo, "status": "active"}, 50, None)
        start = utc_now().date()
        rows = [n for n in rows if date.fromisoformat(str(n["date"])) >= start]
        rows.sort(key=lambda n: str(n["date"]))
        return rows

    async def create_notice(self, body: NoticeInput) -> Document:
        check_ubigeo(body.ubigeo)
        profile = await profile_of(self.repository, self.uid)
        role = profile.get("role")
        if role not in MODERATORS:
            raise api_error(403, "forbidden_role")
        if role == "municipal" and profile.get("municipal_ubigeo") != body.ubigeo:
            raise api_error(403, "forbidden_district")
        notice_id = newest_first_id()
        notice = {
            "id": notice_id, "ubigeo": body.ubigeo, "type": body.type, "date": body.date.isoformat(),
            "sector": body.sector, "text": body.text, "author_alias": profile["display_name"],
            "author_uid": self.uid, "created_at": utc_now(), "status": "active",
        }

        async def create(transaction: Transaction) -> Document:
            transaction.set(f"{NOTICES}/{notice_id}", notice)
            return notice

        return await self.repository.atomic(create)

    # ---------- Miembros, impacto y cifras ----------
    async def join(self, body: JoinInput) -> Document:
        check_ubigeo(body.ubigeo)
        await profile_of(self.repository, self.uid)

        async def join(transaction: Transaction) -> None:
            member = await transaction.get(f"{MEMBERS}/{self.uid}")
            if member is not None:
                return
            keys = stat_keys(body.ubigeo)
            stats = await read_stats(transaction, keys)
            transaction.set(f"{MEMBERS}/{self.uid}", {
                "ubigeo": body.ubigeo, "joined_at": utc_now(), "has_clean_room": False,
                "impact_day": None, "impact_today": 0,
            })
            bump(transaction, stats, keys, "members", 1)

        await self.repository.atomic(join)
        return await self.membership()

    async def impact(self, body: ImpactInput) -> None:
        check_ubigeo(body.ubigeo)

        async def record(transaction: Transaction) -> None:
            member = await transaction.get(f"{MEMBERS}/{self.uid}")
            ubigeo = body.ubigeo or (member or {}).get("ubigeo")
            keys = stat_keys(ubigeo)
            stats = await read_stats(transaction, keys)
            if member is None:
                member = {"ubigeo": ubigeo, "joined_at": utc_now(), "has_clean_room": False,
                          "impact_day": None, "impact_today": 0}
                bump(transaction, stats, keys, "members", 1)
            if member.get("impact_day") != today():
                member.update(impact_day=today(), impact_today=0)
            allowed = max(0, MAX_IMPACT_PER_DAY - int(member.get("impact_today") or 0))
            delta = min(body.criaderos_delta, allowed)
            member["impact_today"] = int(member.get("impact_today") or 0) + delta
            if delta:
                bump(transaction, stats, keys, "criaderos_eliminados", delta)
            if body.clean_rooms > 0 and not member.get("has_clean_room"):
                member["has_clean_room"] = True
                bump(transaction, stats, keys, "homes_with_clean_room", 1)
            transaction.set(f"{MEMBERS}/{self.uid}", member)

        await self.repository.atomic(record)

    async def stats(self, ubigeo: str | None) -> Document:
        check_ubigeo(ubigeo)
        doc = await self.repository.get(f"{STATS}/{ubigeo or 'global'}") or {}
        result: Document = {"updated_at": doc.get("updated_at")}
        for field in STAT_FIELDS:
            value = int(doc.get(field) or 0)
            # Supresión de celdas pequeñas (PRIVACY.md): en un distrito, menos de 5 no se muestra
            result[field] = None if ubigeo and value < SMALL_CELL else value
        return result
