#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collected.json을 Discord Webhook Embed 하나로 전송합니다."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "collected.json"
WEBHOOK_ENV = "DISCORD_WEBHOOK_URL"
LICENSE_URLS = {
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
}


class BotError(Exception):
    """안전한 사용자 안내를 위한 오류."""


def set_utf8_output() -> None:
    # Windows PowerShell 등에서 한글 출력이 깨지지 않도록 설정한다.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")


def load_data() -> dict[str, Any]:
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BotError("collected.json 파일을 찾을 수 없습니다.") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BotError(f"collected.json을 읽을 수 없습니다: {exc.__class__.__name__}") from exc
    if not isinstance(data, dict):
        raise BotError("collected.json 최상위 값은 객체여야 합니다.")
    return data


def required_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BotError(f"필수 항목이 비어 있거나 문자열이 아닙니다: {label}")
    return value.strip()


def make_embed(data: dict[str, Any]) -> dict[str, Any]:
    # 원본 JSON의 정보만 구성하고, 빠진 정보는 임의로 채우지 않는다.
    title = required_text(data.get("title"), "title")
    source_name = required_text(data.get("source_name"), "source_name")
    source_url = required_text(data.get("source_url"), "source_url")
    if not source_url.startswith(("https://", "http://")):
        raise BotError("source_url은 HTTP 또는 HTTPS 주소여야 합니다.")
    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise BotError("collected.json의 items가 비어 있거나 목록이 아닙니다.")
    if len(items) > 25:
        raise BotError("Discord Embed 하나는 필드를 최대 25개까지 표시할 수 있습니다.")

    fields = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise BotError(f"{index}번째 항목이 객체가 아닙니다.")
        field_title = required_text(item.get("title"), f"items[{index}].title")
        detail = required_text(item.get("detail"), f"items[{index}].detail")
        item_url = required_text(item.get("url"), f"items[{index}].url")
        if not item_url.startswith(("https://", "http://")):
            raise BotError(f"items[{index}].url은 HTTP 또는 HTTPS 주소여야 합니다.")
        value = f"{detail}\n[원문 링크](<{item_url}>)"
        if len(field_title) > 256 or len(value) > 1024:
            raise BotError(f"{index}번째 항목이 Discord 필드 길이 제한을 넘습니다.")
        fields.append({"name": field_title, "value": value, "inline": False})

    license_value = data.get("license")
    if license_value is None:
        description = f"출처: [{source_name}](<{source_url}>)"
    else:
        license_name = required_text(license_value, "license")
        license_url = LICENSE_URLS.get(license_name)
        if not license_url:
            raise BotError(f"지원하지 않는 라이선스입니다: {license_name}")
        description = (
            f"출처: [{source_name}](<{source_url}>)\n"
            f"데이터 가공: {license_name} ([라이선스](<{license_url}>))"
        )

    embed = {"title": title, "description": description, "fields": fields}
    if len(title) > 256 or len(description) > 4096:
        raise BotError("Embed 제목 또는 출처·라이선스 설명이 Discord 길이 제한을 넘습니다.")
    total_chars = len(title) + len(description) + sum(len(f["name"]) + len(f["value"]) for f in fields)
    if total_chars > 6000:
        raise BotError("Embed 전체 글자 수가 Discord의 6,000자 제한을 넘습니다.")

    # 전송 직전에도 항목 수, 필드 수, 배치 형태 및 출처 표기를 검사한다.
    if len(fields) != len(items) or any(field["inline"] is not False for field in fields):
        raise BotError("Embed 필드 수 또는 inline 설정 검증에 실패했습니다.")
    if "출처:" not in description or (license_value is not None and "데이터 가공:" not in description):
        raise BotError("출처 또는 라이선스 표시가 빠졌습니다.")
    payload = {"embeds": [embed]}
    if len(payload["embeds"]) != 1 or len(payload["embeds"][0]["fields"]) != len(items):
        raise BotError("전송 Embed와 원본 항목 수가 일치하지 않습니다.")
    return payload


def preview(payload: dict[str, Any], item_count: int) -> None:
    # 미리보기에는 URL 비밀값이 포함되지 않으며 메시지 본문만 출력한다.
    print("전송하지 않는 미리보기입니다.")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"검증 결과: Embed {len(payload['embeds'])}개, 필드 {len(payload['embeds'][0]['fields'])}개, 원본 항목 {item_count}개")


def send(payload: dict[str, Any], webhook_url: str) -> int:
    request = Request(
        webhook_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "cnc-discord-notifier/1.0"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            status = response.status
    except HTTPError as exc:
        # HTTPError 문자열에는 웹후크 주소가 포함될 수 있으므로 출력하지 않는다.
        if exc.code in (401, 404):
            print("전송 실패: 웹후크가 유효하지 않거나 삭제되었습니다. 새 웹후크를 만든 뒤 설정하세요.", file=sys.stderr)
        elif exc.code == 429:
            wait = exc.headers.get("Retry-After", "응답에 표시된 시간")
            print(f"전송 실패: HTTP 429 요청 제한입니다. Retry-After({wait})만큼 기다린 뒤 수동으로 다시 실행하세요. 자동 재전송하지 않았습니다.", file=sys.stderr)
        else:
            print(f"전송 실패: Discord가 HTTP {exc.code}을 반환했습니다. 자동 재전송하지 않았습니다.", file=sys.stderr)
        return 1
    except (URLError, TimeoutError, OSError) as exc:
        # 응답을 받지 못했으면 Discord에 도착했는지 불확실할 수 있다.
        print(f"전송 결과 불확실: 네트워크 오류({exc.__class__.__name__})입니다. 중복 방지를 위해 자동 재전송하지 않았습니다.", file=sys.stderr)
        return 2

    if status == 204:
        print("전송 요청 성공(HTTP 204). 채널 화면에서 항목이 모두 표시되는지는 별도 확인이 필요합니다.")
        return 0
    print(f"전송 결과 불확실: 예상한 HTTP 204 대신 HTTP {status}를 받았습니다. 자동 재전송하지 않았습니다.", file=sys.stderr)
    return 2


def main() -> int:
    set_utf8_output()
    parser = argparse.ArgumentParser(description="collected.json을 Discord Webhook으로 알립니다.")
    parser.add_argument("--send", action="store_true", help="미리보기 대신 실제 전송")
    args = parser.parse_args()
    try:
        data = load_data()
        payload = make_embed(data)
    except BotError as exc:
        print(f"구성 실패: {exc}", file=sys.stderr)
        return 1

    item_count = len(data["items"])
    if not args.send:
        preview(payload, item_count)
        return 0

    webhook_url = os.environ.get(WEBHOOK_ENV)
    if not webhook_url:
        print("전송하지 않았습니다. 실습 자료의 안내에 따라 DISCORD_WEBHOOK_URL 환경 변수를 설정한 뒤 다시 실행하세요. 현재 프로그램에서 새 환경 변수를 읽지 못하면 터미널을 새로 열어 실행하세요.", file=sys.stderr)
        return 1
    return send(payload, webhook_url)


if __name__ == "__main__":
    raise SystemExit(main())
