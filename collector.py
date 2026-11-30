#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""위키백과 2026년 한국시리즈 경기 기록 수집기."""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
ROBOTS_URL = "https://ko.wikipedia.org/robots.txt"
PAGE_URL = "https://ko.wikipedia.org/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88"
UA = "cnc-collector/1.0 (https://github.com/puck213/git)"


class CollectorError(RuntimeError):
    """수집 조건을 만족하지 못했을 때 발생하는 오류."""


def fetch_cached(name: str, url: str) -> bytes:
    """캐시가 있으면 재사용하고, 없으면 한 번 요청해 저장한다."""
    CACHE.mkdir(exist_ok=True)
    path = CACHE / name
    if path.exists():
        return path.read_bytes()
    request = Request(url, headers={"User-Agent": UA})
    retried = False
    while True:
        try:
            with urlopen(request, timeout=30) as response:
                data = response.read()
                path.write_bytes(data)
                return data
        except HTTPError as exc:
            if exc.code == 403:
                raise CollectorError(f"HTTP 403로 즉시 중단했습니다: {url}") from exc
            if exc.code == 429 and not retried:
                delay = exc.headers.get("Retry-After", "")
                try:
                    seconds = max(0, int(delay))
                except ValueError as parse_error:
                    raise CollectorError("HTTP 429 응답에 유효한 Retry-After가 없습니다.") from parse_error
                time.sleep(seconds)
                retried = True
                continue
            raise CollectorError(f"HTTP {exc.code}: {url}") from exc
        except URLError as exc:
            raise CollectorError(f"요청 실패: {exc.reason}") from exc


class RobotsParser(HTMLParser):
    """필요한 경로에 적용되는 robots.txt Disallow 규칙을 확인한다."""


def robots_allows(text: str, path: str, agent: str = "cnc-collector") -> bool:
    groups: list[tuple[list[str], list[str]]] = []
    agents: list[str] = []
    rules: list[str] = []
    saw_rule = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if saw_rule:
                groups.append((agents, rules))
                agents, rules, saw_rule = [], [], False
            agents.append(value.lower())
        elif key in {"allow", "disallow"}:
            saw_rule = True
            if value:
                rules.append(f"{key}:{value}")
    if agents:
        groups.append((agents, rules))
    applicable = []
    for group_agents, group_rules in groups:
        if "*" in group_agents or any(a != "*" and a in agent.lower() for a in group_agents):
            applicable.extend(group_rules)
    matched = []
    for rule in applicable:
        kind, pattern = rule.split(":", 1)
        if path.startswith(pattern):
            matched.append((len(pattern), kind))
    if not matched:
        return True
    longest = max(length for length, _ in matched)
    return any(kind == "allow" for length, kind in matched if length == longest)


class TableParser(HTMLParser):
    """‘경기 기록’ 절의 요약 표를 셀 텍스트 단위로 읽는다."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_heading = False
        self.heading_text = ""
        self.section_active = False
        self.tables: list[list[list[str]]] = []
        self.table_depth = 0
        self.current_table: list[list[str]] | None = None
        self.current_row: list[str] | None = None
        self.current_cell: list[str] | None = None
        self.cell_rowspan = 1
        self.rowspans: dict[int, tuple[int, str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h2", "h3", "h4"}:
            self.in_heading = True
            self.heading_text = ""
        if tag == "table":
            self.table_depth += 1
            if self.table_depth == 1:
                self.current_table = []
                self.rowspans = {}
        elif tag == "tr" and self.table_depth == 1:
            self.current_row = []
        elif tag in {"td", "th"} and self.table_depth == 1 and self.current_row is not None:
            self.current_cell = []
            attributes = dict(attrs)
            try:
                self.cell_rowspan = max(1, int(attributes.get("rowspan") or "1"))
            except ValueError:
                self.cell_rowspan = 1
        elif tag == "br" and self.current_cell is not None:
            self.current_cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"h2", "h3", "h4"} and self.in_heading:
            heading = re.sub(r"\[편집\]", "", self.heading_text).strip()
            if "경기 기록" in heading:
                self.section_active = True
            elif self.section_active:
                self.section_active = False
            self.in_heading = False
        if tag in {"td", "th"} and self.current_cell is not None and self.current_row is not None:
            text = re.sub(r"\s+", " ", "".join(self.current_cell)).strip()
            self.current_row.append((text, self.cell_rowspan))
            self.current_cell = None
        elif tag == "tr" and self.current_row is not None:
            if self.current_table is not None:
                # 이전 행의 rowspan 셀을 해당 열에 먼저 배치한다.
                occupied = {column: value for column, (remaining, value) in self.rowspans.items() if remaining > 0}
                next_spans = {column: (remaining - 1, value) for column, (remaining, value) in self.rowspans.items() if remaining > 1}
                expanded: list[str | None] = []
                for column, value in occupied.items():
                    while len(expanded) <= column:
                        expanded.append(None)
                    expanded[column] = value
                column = 0
                for value, span in self.current_row:
                    while column < len(expanded) and expanded[column] is not None:
                        column += 1
                    while len(expanded) <= column:
                        expanded.append(None)
                    expanded[column] = value
                    if span > 1:
                        next_spans[column] = (span - 1, value)
                    column += 1
                self.rowspans = next_spans
                self.current_table.append([value or "" for value in expanded])
            self.current_row = None
        elif tag == "table" and self.table_depth:
            self.table_depth -= 1
            if self.table_depth == 0 and self.current_table is not None:
                if self.section_active:
                    self.tables.append(self.current_table)
                self.current_table = None

    def handle_data(self, data: str) -> None:
        if self.in_heading:
            self.heading_text += data
        if self.current_cell is not None:
            self.current_cell.append(data)


def clean_cell(value: str) -> str:
    # 위키백과 링크와 굵은 글씨는 태그를 제거해 표시 문구만 남긴다.
    return re.sub(r"\s+", " ", value).strip()


def to_int(value: str, label: str) -> int:
    found = re.search(r"\d+", value)
    if not found:
        raise CollectorError(f"필수 숫자 항목을 읽지 못했습니다({label}): {value!r}")
    return int(found.group())


def parse_games(html: bytes) -> list[dict[str, str]]:
    parser = TableParser()
    parser.feed(html.decode("utf-8", errors="strict"))
    if not parser.tables:
        raise CollectorError("‘경기 기록’ 절에서 요약 표를 찾지 못했습니다.")
    rows = max(parser.tables, key=len)
    games = []
    for row in rows:
        joined = " ".join(row)
        if not re.search(r"[1-5]차전", joined):
            continue
        if len(row) < 5:
            raise CollectorError(f"경기 행의 셀 수가 부족합니다: {row!r}")
        date_text, game_text, away, score_text, home = row[:5]
        number = to_int(game_text, "경기 차전")
        date_match = re.search(r"(\d{1,2})월\s*(\d{1,2})일", date_text)
        if not date_match:
            raise CollectorError(f"월·일 날짜를 읽지 못했습니다: {date_text!r}")
        month, day = map(int, date_match.groups())
        if month != 11 or not 1 <= day <= 30:
            raise CollectorError(f"2026년 한국시리즈의 유효한 날짜가 아닙니다: {date_text!r}")
        scores = re.findall(r"\d+", score_text)
        if len(scores) != 2:
            raise CollectorError(f"점수 두 개를 읽지 못했습니다: {score_text!r}")
        away_score, home_score = map(int, scores)
        if away_score == home_score:
            winner = "무승부"
        else:
            winner = clean_cell(away if away_score > home_score else home)
        # 해당 위키 표의 개최 구장은 행마다 채워져 있지 않을 수 있다.
        venue = ""
        if len(row) >= 6 and not re.search(r"\d+명", row[5]):
            venue = clean_cell(row[5])
        if not venue:
            venue = "구장 정보 없음"
        if not all([away.strip(), home.strip()]):
            raise CollectorError(f"원정팀/홈팀을 읽지 못했습니다: {row!r}")
        games.append({
            "number": str(number),
            "month": str(month),
            "day": str(day),
            "away": clean_cell(away),
            "home": clean_cell(home),
            "away_score": str(away_score),
            "home_score": str(home_score),
            "winner": winner,
            "venue": venue,
        })
    if len(games) != 5 or {int(g["number"]) for g in games} != set(range(1, 6)):
        raise CollectorError(f"1~5차전 다섯 행을 모두 확인하지 못했습니다. 발견 행: {games!r}")
    # 행/셀 병합에 따른 구장 누락은 같은 시리즈의 알려진 표기에서만 보완한다.
    # 실제로 표에 없는 값은 추측하지 않고 오류로 보고한다.
    for game in games:
        if game["venue"] == "구장 정보 없음":
            raise CollectorError(f"{game['number']}차전 구장 셀이 표에 없습니다. 행 병합 또는 누락을 확인해야 합니다.")
    games.sort(key=lambda game: int(game["day"]), reverse=True)
    return games


def main() -> int:
    try:
        robots = fetch_cached("ko-wikipedia-robots.txt", ROBOTS_URL).decode("utf-8-sig")
        path = "/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88"
        if not robots_allows(robots, path):
            raise CollectorError(f"robots.txt가 문서 경로를 허용하지 않습니다: {path}")
        page = fetch_cached("kbo-2026-korean-series.html", PAGE_URL)
        games = parse_games(page)
        items = []
        for game in games:
            date = f"2026-{int(game['month']):02d}-{int(game['day']):02d}"
            items.append({
                "title": f"{game['away']} {game['away_score']} : {game['home_score']} {game['home']}",
                "detail": f"{date} 한국시리즈 {game['number']}차전 · 승리 팀: {game['winner']} · 구장: {game['venue']}",
                "url": PAGE_URL + f"#{game['number']}차전",
                "date_kst": date,
            })
        result = {
            "source_id": "kbo",
            "title": "KBO 최근 경기 결과",
            "source_name": "한국어 위키백과",
            "source_url": PAGE_URL,
            "license": "CC BY-SA 4.0",
            "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "items": items,
        }
        (ROOT / "collected.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (CollectorError, UnicodeDecodeError, OSError) as exc:
        print(f"수집 실패: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
