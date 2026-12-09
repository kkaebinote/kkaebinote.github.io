#!/usr/bin/env python3
"""깨비지지 도술 빌더 '유저 추천' 인기 덱 → data/decks.json (간편체크 '추천 덱').

- 전체 인기(sort=popular)·오늘 인기(sort=today) 목록을 덱 빌더 화면과 같은 주소로 읽는다.
- 요청은 정렬별 최대 3페이지(15개씩)라 한 번 실행에 많아야 6번. 깨비지지 약관(과도한 자동 요청 금지,
  출처 없는 대량 복제 금지)에 맞춰 단일·광역·PvP별 상위 3개의 이름·작성자·추천 수·도술 순서만 저장하고
  빌드 설명 본문은 가져오지 않는다. 화면에는 출처와 링크를 붙인다.
- '오늘 인기'는 하루 동안 쌓이므로, 날짜가 바뀌면 직전 스냅샷을 yesterday 로 넘겨 아침에 목록이
  비어 있어도 어제 결과를 보여 줄 수 있게 한다.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from curl_cffi import requests as cffi_requests
except ImportError:  # 로컬 테스트용
    cffi_requests = None

KST = timezone(timedelta(hours=9))
API = "https://kkaebigg.com/guilds/api/deck-builds?sort={sort}&page={page}&slots=8"
PAGE = "https://kkaebigg.com/deck/"
OUT = Path(__file__).resolve().parent.parent / "data" / "decks.json"
TYPES = ("single", "aoe", "pvp")
TOP = 3
MAX_PAGES = 3


def get_json(url: str) -> dict:
    if cffi_requests is not None:
        r = cffi_requests.get(url, impersonate="chrome", timeout=20, headers={"Referer": PAGE})
        r.raise_for_status()
        return r.json()
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
        "Accept": "application/json", "Referer": PAGE})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def slim(item: dict, sort: str) -> dict:
    """덱 1개를 화면에 필요한 필드만 남긴다 (본문·댓글 내용은 저장 안 함)."""
    slots = item.get("slots") or []
    tr = item.get("tr") or []
    brk = {s.get("name"): t for s, t in zip(slots, tr) if t}  # 슬롯별 돌파 단계 → 도술 이름 기준
    author = item.get("author") or {}
    d = {
        "id": item.get("id"),
        "name": (item.get("name") or "").strip(),
        "type": item.get("type"),
        "author": author.get("name") or "익명",
        "likes": int(item.get("likes") or 0),
        "tags": item.get("tags") or [],
        "order": [o.get("name") for o in item.get("order") or [] if o.get("name")],
        "ult": (item.get("ult") or {}).get("name"),
    }
    if brk:
        d["brk"] = {k: v for k, v in brk.items() if k in d["order"]}
    if sort == "today":
        d["today"] = int(item.get("likes_today") or 0)
    return d


def pick(items: list[dict], sort: str) -> dict:
    key = (lambda x: (x.get("today", 0), x["likes"])) if sort == "today" else (lambda x: x["likes"])
    out = {}
    for t in TYPES:
        rows = [x for x in items if x.get("type") == t and x["order"] and (sort != "today" or x.get("today", 0) > 0)]
        out[t] = sorted(rows, key=key, reverse=True)[:TOP]
    return out


def fetch(sort: str) -> list[dict]:
    items: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        j = get_json(API.format(sort=sort, page=page))
        items += [slim(x, sort) for x in j.get("items") or []]
        got = pick(items, sort)
        if all(len(got[t]) >= TOP for t in TYPES) or page >= int(j.get("pages") or 1):
            break
        time.sleep(1.5)
    return items


def merge(old: dict, popular: list[dict], today: list[dict], now: datetime) -> dict:
    day = now.strftime("%Y-%m-%d")
    stamp = now.strftime("%Y-%m-%dT%H:%M+09:00")
    prev = (old or {}).get("today") or {}
    yesterday = (old or {}).get("yesterday")
    if prev.get("date") and prev["date"] != day:  # 날짜가 바뀜 → 어제의 마지막 스냅샷 보관
        yesterday = prev
    return {
        "_help": "scripts/decks.py 가 GitHub Actions(decks)로 갱신. 깨비지지 도술 빌더 '유저 추천' 목록의 단일·광역·PvP 상위 3개. 손으로 고치지 말 것.",
        "updated_at": stamp,
        "source": ["깨비지지 도술 빌더 · 유저 추천", PAGE],
        "popular": {"at": stamp, "items": pick(popular, "popular")},
        "today": {"date": day, "at": stamp, "items": pick(today, "today")},
        "yesterday": yesterday,
    }


def main() -> int:
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except ValueError:
            old = {}
    try:
        popular = fetch("popular")
        time.sleep(1.5)
        today = fetch("today")
    except Exception as e:  # 실패하면 기존 파일 유지
        print(f"! 깨비지지 덱 목록 실패: {e}", file=sys.stderr)
        return 1
    if not any(pick(popular, "popular").values()):
        print("! 전체 인기 목록이 비어 있어 저장하지 않음", file=sys.stderr)
        return 1
    data = merge(old, popular, today, datetime.now(KST))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = {k: sum(len(v) for v in data[k]["items"].values()) for k in ("popular", "today")}
    print(f"decks.json: 전체 {n['popular']}개, 오늘 {n['today']}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
