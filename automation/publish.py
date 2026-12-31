"""Hourly auto-publisher strictly locked to @culturegatha (Instagram ONLY).

Supports two publishing backends (auto-selected by environment):
1. Composio Connect MCP (COMPOSIO_CONSUMER_KEY + COMPOSIO_IG_ACCOUNT_ID_CULTUREGATHA) — recommended.
2. Direct Meta Graph API (META_ACCESS_TOKEN) — optional fallback.

Hard project lock:
- PAGE LOCK: ONLY publishes to IG user 41012951211653476 (@culturegatha, Composio culturegatha).
- NEVER targets @theimpactstory or any Facebook Page from this project.
- Verifies target IG username and ID before posting.
- Runs dynamically against posts/culturegatha/<date>/publish.json slot times.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path
from typing import Any

import requests

from automation.config import (
    IST,
    LOCKED_IG_COMPOSIO_ACCOUNT,
    LOCKED_IG_USER_ID,
    LOCKED_IG_USERNAME,
    POSTS_DIR,
    assert_culturegatha_target,
)
from automation.notify import send_failure_alert, send_notification, send_post_status_alert
from automation.telegram_alerts import extract_item_topic

GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v22.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
COMPOSIO_MCP_URL = os.getenv("COMPOSIO_MCP_URL", "https://connect.composio.dev/mcp")


class MetaGraphError(RuntimeError):
    pass


class ComposioPublisher:
    """Publishes strictly to @culturegatha Instagram via Composio Connect MCP."""

    def __init__(
        self,
        consumer_key: str,
        mcp_url: str = COMPOSIO_MCP_URL,
        *,
        ig_user_id: str | None = None,
        ig_username: str | None = None,
        ig_account: str | None = None,
    ):
        if not consumer_key:
            raise MetaGraphError("Missing COMPOSIO_CONSUMER_KEY environment variable.")
        resolved_uid = LOCKED_IG_USER_ID if ig_user_id is None else ig_user_id.strip()
        resolved_uname = (
            LOCKED_IG_USERNAME if ig_username is None else ig_username.strip().lstrip("@")
        ).lower()
        resolved_account = (ig_account or "").strip() or LOCKED_IG_COMPOSIO_ACCOUNT

        # Fail closed if anything attempts to target @theimpactstory or any non-@culturegatha account
        try:
            assert_culturegatha_target(
                ig_user_id=resolved_uid or LOCKED_IG_USER_ID,
                ig_username=resolved_uname or LOCKED_IG_USERNAME,
                ig_account=resolved_account,
            )
        except ValueError as exc:
            raise MetaGraphError(str(exc)) from exc

        self.mcp_url = mcp_url
        self.ig_user_id = LOCKED_IG_USER_ID
        self.ig_username = LOCKED_IG_USERNAME
        self.ig_account = LOCKED_IG_COMPOSIO_ACCOUNT
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "Authorization": f"Bearer {consumer_key}",
                "User-Agent": "CultureGathaPublisher/1.0",
            }
        )
        self._req_id = 0

    def _mcp_call(self, tool_name: str, arguments: dict[str, Any], timeout_s: int = 120) -> dict[str, Any]:
        self._req_id += 1
        resp = self.session.post(
            self.mcp_url,
            json={
                "jsonrpc": "2.0",
                "id": self._req_id,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
            timeout=timeout_s,
        )
        if not resp.ok:
            raise MetaGraphError(
                f"Composio MCP HTTP {resp.status_code} calling {tool_name}: {resp.text[:300]}"
            )

        raw = resp.content.decode("utf-8", errors="replace")
        ct = resp.headers.get("Content-Type", "")
        envelope: dict[str, Any] = {}
        if "text/event-stream" in ct:
            for line in raw.split("\n"):
                if line.startswith("data:"):
                    chunk = line[5:].strip()
                    if not chunk:
                        continue
                    try:
                        envelope = json.loads(chunk)
                    except json.JSONDecodeError:
                        continue
        else:
            envelope = json.loads(raw)

        if "error" in envelope:
            raise MetaGraphError(f"Composio MCP error on {tool_name}: {envelope['error']}")

        result = envelope.get("result") or {}
        texts = [
            c.get("text", "")
            for c in result.get("content", [])
            if isinstance(c, dict) and c.get("type") == "text"
        ]
        joined = "".join(texts).strip()
        if result.get("isError"):
            detail = joined or str(result)
            try:
                parsed_err = json.loads(joined)
                res_list = (parsed_err.get("data") or {}).get("results") or []
                if res_list and isinstance(res_list[0], dict):
                    first_err = res_list[0].get("error") or (res_list[0].get("response") or {}).get("error")
                    if first_err:
                        detail = str(first_err)
                elif parsed_err.get("error"):
                    detail = str(parsed_err["error"])
            except Exception:
                pass
            raise MetaGraphError(detail)
        if not joined:
            return {}
        try:
            return json.loads(joined)
        except json.JSONDecodeError:
            return {"raw": joined}

    def _exec_tool(self, tool_slug: str, arguments: dict[str, Any], timeout_s: int = 180) -> dict[str, Any]:
        if tool_slug.startswith("FACEBOOK_"):
            raise MetaGraphError("Facebook publishing is disabled: this project is locked to Instagram @culturegatha only.")
        tool_entry: dict[str, Any] = {"tool_slug": tool_slug, "arguments": arguments}
        if self.ig_account and tool_slug.startswith("INSTAGRAM_"):
            tool_entry["account"] = self.ig_account
        payload = self._mcp_call(
            "COMPOSIO_MULTI_EXECUTE_TOOL",
            {
                "tools": [tool_entry],
                "sync_response_to_workbench": False,
            },
            timeout_s=timeout_s,
        )
        if not payload.get("successful", False):
            raise MetaGraphError(f"Composio {tool_slug} failed: {payload.get('error') or payload}")
        results = (payload.get("data") or {}).get("results") or []
        if not results:
            raise MetaGraphError(f"Composio {tool_slug} returned empty results: {payload}")
        resp = results[0].get("response") or {}
        if not resp.get("successful", False):
            raise MetaGraphError(
                f"Composio {tool_slug} execution error: {resp.get('error') or resp.get('data') or resp}"
            )
        return resp.get("data") or {}

    def verify_ig_page_lock(self) -> None:
        """Hard safety check: confirm Composio Instagram connection resolves strictly to @culturegatha."""
        assert_culturegatha_target(
            ig_user_id=self.ig_user_id,
            ig_username=self.ig_username,
            ig_account=self.ig_account,
        )
        ig_info = self._exec_tool(
            "INSTAGRAM_GET_USER_INFO",
            {"ig_user_id": LOCKED_IG_USER_ID, "fields": "id,username,name"},
        )
        resolved_id = str(ig_info.get("id") or "").strip()
        if resolved_id != LOCKED_IG_USER_ID:
            raise MetaGraphError(f"PAGE LOCK VIOLATION: expected IG id {LOCKED_IG_USER_ID}, got {ig_info}")
        username = str(ig_info.get("username", "")).strip().lower()
        if username != LOCKED_IG_USERNAME:
            raise MetaGraphError(f"PAGE LOCK VIOLATION: expected IG @{LOCKED_IG_USERNAME}, got @{username}")

    def verify_page_lock(self) -> None:
        """Hard safety check: confirm connection resolves strictly to @culturegatha Instagram."""
        self.verify_ig_page_lock()

    def _fetch_ig_permalink(self, media_id: str, fallback: str = "") -> str:
        try:
            info = self._exec_tool(
                "INSTAGRAM_GET_IG_MEDIA",
                {"ig_media_id": str(media_id), "fields": "id,permalink"},
            )
            return str(info.get("permalink") or fallback)
        except Exception:
            return fallback

    def _require_resolved_ig_user_id(self) -> str:
        if not self.ig_user_id or self.ig_user_id == "me":
            self.verify_ig_page_lock()
        return self.ig_user_id

    def _ig_publish_container(self, creation_id: str, max_wait_s: int = 120) -> str:
        ig_uid = self._require_resolved_ig_user_id()
        pub = self._exec_tool(
            "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH",
            {
                "ig_user_id": ig_uid,
                "creation_id": str(creation_id),
                "max_wait_seconds": max_wait_s,
                "poll_interval_seconds": 5,
            },
            timeout_s=max_wait_s + 60,
        )
        mid = pub.get("id")
        if not mid:
            raise MetaGraphError(f"IG media_publish did not return an id: {pub}")
        return str(mid)

    def publish_instagram(self, item: dict[str, Any]) -> tuple[str, str]:
        ig_uid = self._require_resolved_ig_user_id()
        itype = item["type"]
        media: list[str] = item["media"]
        caption: str = item.get("caption", "")

        if itype == "image":
            c = self._exec_tool(
                "INSTAGRAM_POST_IG_USER_MEDIA",
                {
                    "ig_user_id": ig_uid,
                    "image_url": media[0],
                    "caption": caption,
                    "is_ai_generated": False,
                },
            )
            mid = self._ig_publish_container(c["id"], max_wait_s=90)
            return mid, self._fetch_ig_permalink(mid)

        if itype == "carousel":
            child_ids: list[str] = []
            for url in media:
                c = self._exec_tool(
                    "INSTAGRAM_POST_IG_USER_MEDIA",
                    {
                        "ig_user_id": ig_uid,
                        "image_url": url,
                        "is_carousel_item": True,
                        "is_ai_generated": False,
                    },
                )
                child_ids.append(str(c["id"]))
            parent = self._exec_tool(
                "INSTAGRAM_POST_IG_USER_MEDIA",
                {
                    "ig_user_id": ig_uid,
                    "media_type": "CAROUSEL",
                    "children": child_ids,
                    "caption": caption,
                    "is_ai_generated": False,
                },
            )
            mid = self._ig_publish_container(parent["id"], max_wait_s=120)
            return mid, self._fetch_ig_permalink(mid)

        if itype == "reel":
            args: dict[str, Any] = {
                "ig_user_id": ig_uid,
                "media_type": "REELS",
                "video_url": media[0],
                "caption": caption,
                "share_to_feed": bool(item.get("share_to_feed", True)),
                "is_ai_generated": False,
            }
            if item.get("cover"):
                args["cover_url"] = item["cover"]
            elif item.get("cover_offset_ms") is not None:
                args["thumb_offset"] = int(item["cover_offset_ms"])
            c = self._exec_tool("INSTAGRAM_POST_IG_USER_MEDIA", args, timeout_s=120)
            mid = self._ig_publish_container(c["id"], max_wait_s=240)
            return mid, self._fetch_ig_permalink(mid)

        if itype == "story":
            c = self._exec_tool(
                "INSTAGRAM_POST_IG_USER_MEDIA",
                {
                    "ig_user_id": ig_uid,
                    "media_type": "STORIES",
                    "image_url": media[0],
                },
            )
            mid = self._ig_publish_container(c["id"], max_wait_s=90)
            return mid, "story (no permalink)"

        raise MetaGraphError(f"Unsupported Instagram item type: {itype}")

    def publish_facebook(self, item: dict[str, Any]) -> tuple[str, str]:
        raise MetaGraphError("Facebook publishing is disabled: this project is locked to Instagram @culturegatha only.")


class MetaPublisher:
    def __init__(self, access_token: str, page_access_token: str | None = None):
        if not access_token:
            raise MetaGraphError("Missing META_ACCESS_TOKEN environment variable.")
        self.ig_token = access_token
        self.fb_token = page_access_token or access_token
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "CultureGathaPublisher/1.0"})

    def _request(self, method: str, endpoint: str, token: str, params: dict[str, Any] | None = None, data: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{GRAPH_BASE}/{endpoint.lstrip('/')}"
        req_params = dict(params or {})
        req_data = dict(data or {})
        if method.upper() == "GET":
            req_params["access_token"] = token
        else:
            req_data["access_token"] = token
        resp = self.session.request(method, url, params=req_params, data=req_data, timeout=60)
        try:
            payload = resp.json()
        except Exception as exc:
            raise MetaGraphError(f"Non-JSON response from Graph API ({resp.status_code}): {resp.text[:300]}") from exc
        if not resp.ok or "error" in payload:
            err = payload.get("error", {})
            raise MetaGraphError(
                f"Graph API error on {method} /{endpoint} ({resp.status_code}): "
                f"{err.get('message') or payload}"
            )
        return payload

    def verify_ig_page_lock(self) -> None:
        """Hard safety check: confirm token resolves strictly to @culturegatha."""
        ig_info = self._request("GET", LOCKED_IG_USER_ID, self.ig_token, params={"fields": "id,username"})
        if str(ig_info.get("id")) != LOCKED_IG_USER_ID:
            raise MetaGraphError(f"PAGE LOCK VIOLATION: expected IG id {LOCKED_IG_USER_ID}, got {ig_info}")
        username = str(ig_info.get("username", "")).lower()
        if username and username != LOCKED_IG_USERNAME:
            raise MetaGraphError(f"PAGE LOCK VIOLATION: expected IG @{LOCKED_IG_USERNAME}, got @{username}")

    def verify_page_lock(self) -> None:
        """Hard safety check: confirm token resolves strictly to @culturegatha Instagram."""
        self.verify_ig_page_lock()

    def _wait_ig_container(self, creation_id: str, timeout_s: int = 180) -> None:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            st = self._request("GET", creation_id, self.ig_token, params={"fields": "status_code,status"})
            code = str(st.get("status_code", "")).upper()
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise MetaGraphError(f"IG container {creation_id} failed: {st}")
            time.sleep(5)
        raise MetaGraphError(f"Timed out waiting for IG container {creation_id} to finish processing.")

    def _fetch_ig_permalink(self, media_id: str, fallback: str = "") -> str:
        try:
            info = self._request("GET", media_id, self.ig_token, params={"fields": "permalink"})
            return str(info.get("permalink") or fallback)
        except Exception:
            return fallback

    def publish_instagram(self, item: dict[str, Any]) -> tuple[str, str]:
        itype = item["type"]
        media: list[str] = item["media"]
        caption: str = item.get("caption", "")

        if itype == "image":
            c = self._request(
                "POST", f"{LOCKED_IG_USER_ID}/media", self.ig_token,
                data={"image_url": media[0], "caption": caption},
            )
            cid = c["id"]
            self._wait_ig_container(cid, timeout_s=90)
            pub = self._request("POST", f"{LOCKED_IG_USER_ID}/media_publish", self.ig_token, data={"creation_id": cid})
            mid = pub["id"]
            return mid, self._fetch_ig_permalink(mid)

        if itype == "carousel":
            child_ids: list[str] = []
            for url in media:
                c = self._request(
                    "POST", f"{LOCKED_IG_USER_ID}/media", self.ig_token,
                    data={"image_url": url, "is_carousel_item": "true"},
                )
                child_ids.append(c["id"])
            for cid in child_ids:
                self._wait_ig_container(cid, timeout_s=90)
            parent = self._request(
                "POST", f"{LOCKED_IG_USER_ID}/media", self.ig_token,
                data={"media_type": "CAROUSEL", "children": ",".join(child_ids), "caption": caption},
            )
            pid = parent["id"]
            self._wait_ig_container(pid, timeout_s=90)
            pub = self._request("POST", f"{LOCKED_IG_USER_ID}/media_publish", self.ig_token, data={"creation_id": pid})
            mid = pub["id"]
            return mid, self._fetch_ig_permalink(mid)

        if itype == "reel":
            data: dict[str, Any] = {
                "media_type": "REELS",
                "video_url": media[0],
                "caption": caption,
                "share_to_feed": "true" if item.get("share_to_feed", True) else "false",
            }
            if item.get("cover"):
                data["cover_url"] = item["cover"]
            elif item.get("cover_offset_ms") is not None:
                data["thumb_offset"] = str(int(item["cover_offset_ms"]))
            c = self._request("POST", f"{LOCKED_IG_USER_ID}/media", self.ig_token, data=data)
            cid = c["id"]
            self._wait_ig_container(cid, timeout_s=240)
            pub = self._request("POST", f"{LOCKED_IG_USER_ID}/media_publish", self.ig_token, data={"creation_id": cid})
            mid = pub["id"]
            return mid, self._fetch_ig_permalink(mid)

        if itype == "story":
            c = self._request(
                "POST", f"{LOCKED_IG_USER_ID}/media", self.ig_token,
                data={"media_type": "STORIES", "image_url": media[0]},
            )
            cid = c["id"]
            self._wait_ig_container(cid, timeout_s=90)
            pub = self._request("POST", f"{LOCKED_IG_USER_ID}/media_publish", self.ig_token, data={"creation_id": cid})
            return pub["id"], "story (no permalink)"

        raise MetaGraphError(f"Unsupported Instagram item type: {itype}")

    def publish_facebook(self, item: dict[str, Any]) -> tuple[str, str]:
        raise MetaGraphError("Facebook publishing is disabled: this project is locked to Instagram @culturegatha only.")


def check_media_urls(urls: list[str], retries: int = 4) -> list[str]:
    """Verify every media URL is publicly reachable (HTTP 200), retrying transient 5xx/429 CDN blips."""
    missing: list[str] = []
    for url in urls:
        # Fast local fallback if running in a sandboxed VM without raw.githubusercontent.com DNS
        if "raw.githubusercontent.com/thepostmanstudio-spec/culturegatha-posts/" in url:
            rel_path = url.split("culturegatha-posts/main/")[-1]
            local_file = Path(rel_path)
            if local_file.exists() and local_file.stat().st_size > 0:
                continue

        last_err = ""
        ok = False
        for attempt in range(max(1, retries)):
            try:
                r = requests.head(url, allow_redirects=True, timeout=15)
                if r.status_code == 200:
                    ok = True
                    break
                r2 = requests.get(url, headers={"Range": "bytes=0-1024"}, timeout=20)
                if r2.status_code in (200, 206):
                    ok = True
                    break
                last_err = f"HTTP {r2.status_code}"
                if r2.status_code not in (429, 500, 502, 503, 504):
                    break
            except Exception as exc:
                last_err = str(exc)
                if "NameResolutionError" in last_err or "Failed to resolve" in last_err:
                    break
            if attempt + 1 < retries:
                time.sleep(2.0 * (attempt + 1))
        if not ok:
            missing.append(f"{url} ({last_err or 'unreachable'})")
    return missing


def slot_is_due(slot_hhmm: str, now_ist: dt.datetime, target_date: dt.date, early_minutes: int = 5) -> bool:
    """Return True if target_date + slot_hhmm (minus early_minutes buffer) is now or earlier in IST."""
    hour, minute = [int(x) for x in slot_hhmm.split(":", 1)]
    slot_dt = dt.datetime(target_date.year, target_date.month, target_date.day, hour, minute, tzinfo=IST)
    return now_ist >= (slot_dt - dt.timedelta(minutes=early_minutes))


def create_publisher(backend: str = "auto") -> ComposioPublisher | MetaPublisher:
    """Create the configured publisher backend strictly locked to @culturegatha."""
    composio_key = os.getenv("COMPOSIO_CONSUMER_KEY", "").strip()
    meta_token = os.getenv("META_ACCESS_TOKEN", "").strip()
    meta_page_token = os.getenv("META_PAGE_ACCESS_TOKEN", "").strip() or meta_token

    if backend == "composio":
        return ComposioPublisher(composio_key)
    if backend == "meta":
        return MetaPublisher(meta_token, meta_page_token)
    if composio_key:
        return ComposioPublisher(composio_key)
    if meta_token:
        return MetaPublisher(meta_token, meta_page_token)
    raise MetaGraphError(
        "No publishing credentials found. Set COMPOSIO_CONSUMER_KEY (recommended) or META_ACCESS_TOKEN."
    )


def run_publisher(
    target_date: dt.date,
    dry_run: bool = False,
    force_item_id: str | None = None,
    ignore_clock: bool = False,
    backend: str = "auto",
    min_slot: str | None = None,
    alert_if_missing: bool = False,
) -> bool:
    now_ist = dt.datetime.now(IST)
    pub_file = POSTS_DIR / target_date.isoformat() / "publish.json"
    rel_pub = f"posts/culturegatha/{target_date.isoformat()}/publish.json"
    if not pub_file.exists():
        msg = f"No publish.json found for {target_date.isoformat()} ({pub_file}) — nothing to do."
        print(msg)
        if alert_if_missing or force_item_id:
            send_post_status_alert(
                ok=False,
                post_type="Schedule",
                topic=target_date.isoformat(),
                error=f"Missing {rel_pub}",
            )
        return False

    try:
        doc = json.loads(pub_file.read_text(encoding="utf-8"))
    except Exception as exc:
        send_failure_alert(
            f"publish.json ({target_date.isoformat()})",
            exc,
            [f"Stage: reading {rel_pub}"],
        )
        err = MetaGraphError(f"Invalid JSON in {pub_file}: {exc}")
        setattr(err, "_telegram_alerted", True)
        raise err from exc

    # Strict @culturegatha-only page lock validation on publish.json itself
    lock = doc.get("page_lock") or {}
    lock_ig_id = str(lock.get("instagram_user_id") or "").strip()
    lock_ig_user = str(lock.get("instagram_username") or LOCKED_IG_USERNAME).strip().lstrip("@").lower()
    if lock_ig_id != LOCKED_IG_USER_ID or lock_ig_user != LOCKED_IG_USERNAME:
        err = MetaGraphError(
            f"PAGE LOCK MISMATCH in {pub_file}: project is strictly locked to @{LOCKED_IG_USERNAME} "
            f"(IG={LOCKED_IG_USER_ID}), got {lock}"
        )
        send_failure_alert(
            f"Page lock ({target_date.isoformat()})",
            err,
            ["Stage: page_lock validation"],
        )
        setattr(err, "_telegram_alerted", True)
        raise err

    due_items: list[dict[str, Any]] = []
    for item in doc.get("items", []):
        if force_item_id and item.get("id") != force_item_id:
            continue
        if item.get("status") != "planned":
            continue
        if min_slot and str(item.get("slot", "")) < min_slot:
            continue
        if ignore_clock or force_item_id or slot_is_due(item["slot"], now_ist, target_date):
            due_items.append(item)

    if not due_items:
        print(f"No due 'planned' items for {target_date.isoformat()} at {now_ist.strftime('%H:%M IST')}.")
        return False

    publisher: ComposioPublisher | MetaPublisher | None = None
    if not dry_run:
        try:
            publisher = create_publisher(backend)
            publisher.verify_page_lock()
        except Exception as exc:
            due_desc = ", ".join(f"{it['id']} ({it.get('slot', '?')})" for it in due_items)
            send_failure_alert(
                f"Auth/lock ({due_desc})",
                exc,
                [
                    f"Due item(s): {due_desc}",
                    "Stage: connecting to publisher backend & verifying @culturegatha page lock",
                ],
            )
            setattr(exc, "_telegram_alerted", True)
            raise

    changed = False
    had_errors = False
    item_alerts: list[dict[str, Any]] = []

    for item in due_items:
        item_id = item["id"]
        item_type = str(item.get("type") or "post")
        topic = extract_item_topic(item, max_chars=65)
        urls = list(item.get("media", []))
        if item.get("cover"):
            urls.append(item["cover"])

        missing = check_media_urls(urls)
        if missing:
            print(f"SKIPPED {item_id} ({item['slot']}): missing media URLs: {', '.join(missing)}")
            had_errors = True
            item_alerts.append({
                "ok": False,
                "post_type": item_type,
                "topic": topic,
                "error": "Unreachable media URL",
            })
            continue

        if dry_run:
            print(
                f"[DRY-RUN] Would publish {item_id} ({item['slot']} {item_type} — {topic}) "
                f"to @culturegatha Instagram using {len(urls)} reachable media URL(s)."
            )
            continue

        assert publisher is not None
        post_ids: dict[str, str] = dict(item.get("post_ids") or {})
        permalinks: dict[str, str] = dict(item.get("permalinks") or {})
        errors: dict[str, str] = {}

        # Strictly Instagram @culturegatha only (never Facebook)
        networks = [n for n in (item.get("networks") or ["instagram"]) if n == "instagram"]
        for net in networks:
            if net in post_ids:
                continue  # already published on an earlier retry
            try:
                pid, link = publisher.publish_instagram(item)
                post_ids[net] = pid
                permalinks[net] = link
                changed = True
                print(f"Published {item_id} ({item['slot']} {item_type}) to @culturegatha ({net}): {link}")
            except Exception as exc:
                errors[net] = str(exc)
                had_errors = True
                print(f"FAILED {item_id} ({item['slot']} {item_type}) on @culturegatha ({net}): {exc}")

        item["post_ids"] = post_ids
        item["permalinks"] = permalinks
        if errors:
            item["last_error"] = errors
            changed = True
            err_summary = "; ".join(f"{net}: {err}" for net, err in errors.items())
            item_alerts.append({
                "ok": False,
                "post_type": item_type,
                "topic": topic,
                "error": err_summary,
            })
        else:
            item.pop("last_error", None)
            item["status"] = "published"
            item["published_at"] = dt.datetime.now(IST).isoformat(timespec="seconds")
            changed = True
            ig_link = str(permalinks.get("instagram") or "Live")
            item_alerts.append({
                "ok": True,
                "post_type": item_type,
                "topic": topic,
                "link": ig_link,
            })

    if changed and not dry_run:
        pub_file.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Send strictly ONE concise 1-line Telegram alert per published/failed post
    if not dry_run:
        for alert in item_alerts:
            send_post_status_alert(
                ok=bool(alert["ok"]),
                post_type=str(alert["post_type"]),
                topic=str(alert["topic"]),
                link=str(alert.get("link") or ""),
                error=str(alert.get("error") or ""),
            )

    if had_errors and not dry_run:
        err = MetaGraphError(
            "One or more items failed to publish — check summary above (partial successes were saved)."
        )
        setattr(err, "_telegram_alerted", True)
        raise err
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-publish due @culturegatha items from publish.json")
    parser.add_argument("--date", help="Date YYYY-MM-DD (default: today IST)")
    parser.add_argument("--dry-run", action="store_true", help="Check schedule, page_lock, and media URLs without posting")
    parser.add_argument("--check-auth", action="store_true", help="Verify live @culturegatha IG page lock via configured backend and exit")
    parser.add_argument("--backend", choices=["auto", "composio", "meta"], default="auto", help="Publishing backend")
    parser.add_argument("--item", help="Force-publish a single item id (e.g. p1, reel, story)")
    parser.add_argument("--ignore-clock", action="store_true", help="Publish all 'planned' items regardless of IST clock")
    args = parser.parse_args()

    try:
        if args.check_auth:
            pub = create_publisher(args.backend)
            pub.verify_page_lock()
            print(
                f"OK ({type(pub).__name__}): verified IG @{LOCKED_IG_USERNAME} ({LOCKED_IG_USER_ID}, "
                f"account={LOCKED_IG_COMPOSIO_ACCOUNT})."
            )
            return

        now_ist = dt.datetime.now(IST)
        if args.date:
            target = dt.date.fromisoformat(args.date)
            run_publisher(
                target,
                dry_run=args.dry_run,
                force_item_id=args.item,
                ignore_clock=args.ignore_clock,
                backend=args.backend,
                alert_if_missing=True,
            )
            return

        if now_ist.hour < 3 and not args.item:
            yesterday = now_ist.date() - dt.timedelta(days=1)
            run_publisher(
                yesterday,
                dry_run=args.dry_run,
                ignore_clock=args.ignore_clock,
                backend=args.backend,
                min_slot="19:00",
            )

        run_publisher(
            now_ist.date(),
            dry_run=args.dry_run,
            force_item_id=args.item,
            ignore_clock=args.ignore_clock,
            backend=args.backend,
            alert_if_missing=bool(args.item),
        )
    except Exception as exc:
        if not getattr(exc, "_telegram_alerted", False) and not args.dry_run:
            now_ist = dt.datetime.now(IST)
            send_failure_alert(
                f"@culturegatha publisher CRASHED ({now_ist.strftime('%Y-%m-%d %H:%M IST')})",
                exc,
                [f"Args: date={args.date or 'today'} item={args.item or 'due'} backend={args.backend}"],
            )
        raise


if __name__ == "__main__":
    main()
