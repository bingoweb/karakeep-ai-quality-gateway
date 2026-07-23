#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
import unicodedata
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_BASE = os.getenv("KARAKEEP_API_BASE", "http://127.0.0.1:3000/api/v1").rstrip("/")
API_KEY_FILE = Path(os.getenv("KARAKEEP_API_KEY_FILE", "/etc/karakeep-list-automation/api-key"))
PAGE_SIZE = int(os.getenv("KARAKEEP_PAGE_SIZE", "100"))


def api_request(method, path, payload=None, expected=(200, 201, 204)):
    api_key = API_KEY_FILE.read_text(encoding="utf-8").strip()
    if not api_key:
        raise RuntimeError("Karakeep API anahtarı dosyası boş.")

    body = None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = Request(f"{API_BASE}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=30) as response:
            status = response.status
            response_body = response.read()
    except HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API hatası: HTTP {error.code} — {error_body}") from error
    except URLError as error:
        raise RuntimeError(f"Karakeep bağlantı hatası: {error.reason}") from error

    if status not in expected:
        raise RuntimeError(f"Beklenmeyen HTTP kodu: {status}")
    if not response_body:
        return None
    return json.loads(response_body.decode("utf-8"))


def normalise_name(value):
    # Matching key only: make Turkish dotted/dotless I and ordinary ASCII-I
    # equivalent so existing lists such as “İnternet”, “internet”, “AI”, and
    # “Ai” are not duplicated because of Unicode case-folding differences.
    folded = unicodedata.normalize("NFKD", str(value).casefold())
    folded = folded.replace("\u0307", "").replace("ı", "i")
    return " ".join(folded.split())


def turkish_title(value):
    value = str(value).replace("-", " ").replace("_", " ")
    words = value.split()
    first_letters = {
        "i": "İ",
        "ı": "I",
        "ğ": "Ğ",
        "ü": "Ü",
        "ş": "Ş",
        "ö": "Ö",
        "ç": "Ç",
    }
    result = []
    for word in words:
        lowered = word.translate(str.maketrans({"I": "ı", "İ": "i"})).lower()
        if not lowered:
            continue
        first = first_letters.get(lowered[0], lowered[0].upper())
        result.append(first + lowered[1:])
    return " ".join(result)


def get_all_bookmarks():
    bookmarks = []
    cursor = None
    while True:
        parameters = {
            "sortOrder": "desc",
            "limit": PAGE_SIZE,
            "includeContent": "false",
        }
        if cursor:
            parameters["cursor"] = cursor
        data = api_request("GET", "/bookmarks?" + urlencode(parameters))
        bookmarks.extend(data.get("bookmarks", []))
        cursor = data.get("nextCursor")
        if not cursor:
            break
    return bookmarks


def get_list_bookmark_ids(list_id):
    bookmark_ids = set()
    cursor = None
    while True:
        parameters = {"limit": PAGE_SIZE}
        if cursor:
            parameters["cursor"] = cursor
        suffix = "?" + urlencode(parameters)
        data = api_request("GET", f"/lists/{list_id}/bookmarks{suffix}")
        for bookmark in data.get("bookmarks", []):
            bookmark_id = bookmark.get("id")
            if bookmark_id:
                bookmark_ids.add(str(bookmark_id))
        cursor = data.get("nextCursor")
        if not cursor:
            break
    return bookmark_ids


def main():
    lists_response = api_request("GET", "/lists")
    existing_lists = lists_response.get("lists", [])
    manual_lists = {
        normalise_name(item["name"]): item
        for item in existing_lists
        if item.get("type") == "manual"
    }
    smart_list_names = {
        normalise_name(item["name"])
        for item in existing_lists
        if item.get("type") == "smart"
    }

    created_count = 0
    added_count = 0
    skipped_count = 0
    list_memberships = {}

    for bookmark in get_all_bookmarks():
        if bookmark.get("taggingStatus") != "success":
            continue

        category_tags = []
        for tag in bookmark.get("tags", []):
            name = str(tag.get("name", "")).strip()
            if tag.get("attachedBy") == "ai" and name.casefold().startswith("liste:"):
                category = name.split(":", 1)[1].strip()
                if category:
                    category_tags.append(category)

        unique_categories = {
            normalise_name(category): category for category in category_tags
        }
        if len(unique_categories) == 0:
            continue
        if len(unique_categories) != 1:
            print(
                f"ATLANDI: {bookmark['id']} için "
                f"{len(unique_categories)} liste etiketi var."
            )
            skipped_count += 1
            continue

        category = next(iter(unique_categories.values()))
        list_name = turkish_title(category)
        list_key = normalise_name(list_name)

        if list_key in smart_list_names:
            print(f"ATLANDI: “{list_name}” aynı adla akıllı liste olarak mevcut.")
            skipped_count += 1
            continue

        bookmark_list = manual_lists.get(list_key)
        if bookmark_list is None:
            bookmark_list = api_request(
                "POST",
                "/lists",
                {
                    "name": list_name,
                    "description": "Yapay zekâ sınıflandırmasıyla otomatik oluşturulan liste.",
                    "icon": "📁",
                    "type": "manual",
                    "parentId": None,
                },
            )
            manual_lists[list_key] = bookmark_list
            list_memberships[bookmark_list["id"]] = set()
            created_count += 1
            print(f"LİSTE OLUŞTURULDU: {list_name}")

        list_id = bookmark_list["id"]
        if list_id not in list_memberships:
            list_memberships[list_id] = get_list_bookmark_ids(list_id)

        bookmark_id = str(bookmark["id"])
        if bookmark_id in list_memberships[list_id]:
            skipped_count += 1
            print(
                f"ZATEN LİSTEDE: {bookmark.get('title') or bookmark['id']} "
                f"→ {list_name}"
            )
            continue

        api_request("PUT", f"/lists/{list_id}/bookmarks/{bookmark_id}")
        list_memberships[list_id].add(bookmark_id)
        added_count += 1
        print(
            f"LİSTEYE EKLENDİ: {bookmark.get('title') or bookmark['id']} "
            f"→ {list_name}"
        )

    print()
    print("=== SONUÇ ===")
    print("Oluşturulan liste:", created_count)
    print("İşlenen yer imi:", added_count)
    print("Atlanan:", skipped_count)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        raise
