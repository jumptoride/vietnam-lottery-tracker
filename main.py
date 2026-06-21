from __future__ import annotations

import argparse
import json
import os
import re
import threading
import urllib.error
import urllib.request
import webbrowser
from copy import deepcopy
from datetime import datetime, timedelta
from html.parser import HTMLParser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


APP_TITLE = "កម្មវិធីតាមដានឆ្នោតវៀតណាម"
DATA_URL = "https://xosoapi.online/ket-qua-xo-so"
STATE_PATH = Path(
    os.environ.get(
        "LOTTERY_STATE_PATH", str(Path(__file__).with_name("lottery_state.json"))
    )
)
MAX_HISTORY = 14

REGION_RELEASE_TIMES = {
    "south": {"label": "Miền Nam", "time": "16:15", "window_minutes": 20},
    "central": {"label": "Miền Trung", "time": "17:15", "window_minutes": 20},
    "north": {"label": "Miền Bắc", "time": "18:15", "window_minutes": 20},
}

WEEKDAY_LABELS_KM = {
    0: "ចន្ទ",
    1: "អង្គារ",
    2: "ពុធ",
    3: "ព្រហស្បតិ៍",
    4: "សុក្រ",
    5: "សៅរ៍",
    6: "អាទិត្យ",
}

WEEKLY_LOTTERY_SCHEDULE = [
    {
        "weekday": 0,
        "label": "ថ្ងៃចន្ទ",
        "north": ["Hà Nội"],
        "central": ["Phú Yên", "Thừa Thiên Huế"],
        "south": ["Cà Mau", "Đồng Tháp", "Hồ Chí Minh"],
    },
    {
        "weekday": 1,
        "label": "ថ្ងៃអង្គារ",
        "north": ["Hà Nội", "Quảng Ninh"],
        "central": ["Đắk Lắk", "Quảng Nam"],
        "south": ["Bạc Liêu", "Bến Tre", "Vũng Tàu"],
    },
    {
        "weekday": 2,
        "label": "ថ្ងៃពុធ",
        "north": ["Bắc Ninh", "Hà Nội"],
        "central": ["Đà Nẵng", "Khánh Hòa"],
        "south": ["Cần Thơ", "Đồng Nai", "Sóc Trăng"],
    },
    {
        "weekday": 3,
        "label": "ថ្ងៃព្រហស្បតិ៍",
        "north": ["Hà Nội"],
        "central": ["Bình Định", "Quảng Bình", "Quảng Trị"],
        "south": ["An Giang", "Bình Thuận", "Tây Ninh"],
    },
    {
        "weekday": 4,
        "label": "ថ្ងៃសុក្រ",
        "north": ["Hà Nội", "Hải Phòng"],
        "central": ["Gia Lai", "Ninh Thuận"],
        "south": ["Bình Dương", "Trà Vinh", "Vĩnh Long"],
    },
    {
        "weekday": 5,
        "label": "ថ្ងៃសៅរ៍",
        "north": ["Hà Nội", "Nam Định"],
        "central": ["Đà Nẵng", "Đắk Nông", "Quảng Ngãi"],
        "south": ["Bình Phước", "Hậu Giang", "Hồ Chí Minh", "Long An"],
    },
    {
        "weekday": 6,
        "label": "ថ្ងៃអាទិត្យ",
        "north": ["Hà Nội", "Thái Bình"],
        "central": ["Khánh Hòa", "Kon Tum", "Thừa Thiên Huế"],
        "south": ["Đà Lạt", "Kiên Giang", "Tiền Giang"],
    },
]

KENO_SCHEDULE = {
    "label": "Vietlott Keno",
    "start": "06:00",
    "end": "21:55",
    "interval_minutes": 10,
}

CAMBODIA_FOLLOWED_STATIONS = [
    {
        "name": "Hồ Chí Minh",
        "region": "Miền Nam",
        "reason": "មានប្រភពប្រវត្តិសាស្ត្របញ្ជាក់ថាឆ្នោត HCMC ពេញនិយមក្នុងចំណោមអ្នកលេងខ្មែរ និងវៀតណាម",
        "evidence": "historical-source",
    },
    {
        "name": "Đồng Nai",
        "region": "Miền Nam",
        "reason": "ខ្សែ miền Nam ត្រូវបានតាមញឹកញាប់នៅកម្ពុជា ហើយស្ថានីនេះចេញជាញឹកញាប់ក្នុងជុំប្រចាំសប្ដាហ៍",
        "evidence": "inferred",
    },
    {
        "name": "Cần Thơ",
        "region": "Miền Nam",
        "reason": "ជាស្ថានី miền Nam ដែលអ្នកលេងខ្មែរតាមច្រើនតាមខ្សែផ្សាយ និងសេវាខ្មែរ",
        "evidence": "inferred",
    },
    {
        "name": "Sóc Trăng",
        "region": "Miền Nam",
        "reason": "ជាស្ថានីភាគត្បូងដែលតែងតែស្ថិតក្នុងការតាមដានរបស់អ្នកលេងខ្មែរ",
        "evidence": "inferred",
    },
    {
        "name": "Tây Ninh",
        "region": "Miền Nam",
        "reason": "ជិតខ្សែព្រំដែនកម្ពុជា ដូច្នេះតែងតែត្រូវបានដាក់ចូលក្នុងបញ្ជីតាមដាន",
        "evidence": "inferred",
    },
    {
        "name": "An Giang",
        "region": "Miền Nam",
        "reason": "ខេត្តជិតតំបន់កម្ពុជា និងស្ថិតក្នុងខ្សែ miền Nam ដែលគេតាមច្រើន",
        "evidence": "inferred",
    },
]

SOUTH_CENTRAL_PRIZE_COUNTS = {
    "Giải Tám": 1,
    "Giải Bảy": 1,
    "Giải Sáu": 3,
    "Giải Năm": 1,
    "Giải Tư": 7,
    "Giải Ba": 2,
    "Giải Nhì": 1,
    "Giải Nhất": 1,
    "Đặc Biệt": 1,
}

NORTH_PRIZE_COUNTS = {
    "Đặc Biệt": 1,
    "Giải Nhất": 1,
    "Giải Nhì": 2,
    "Giải Ba": 6,
    "Giải Tư": 4,
    "Giải Năm": 6,
    "Giải Sáu": 3,
    "Giải Bảy": 4,
}

SAMPLE_VISIBLE_TEXT = """
Kết Quả Xổ Số Hôm Nay
Thứ Tư, 08/04/2026
Xổ Số Miền Nam
Giải
Cần Thơ
Sóc Trăng
Đồng Nai
Giải Tám
91
21
13
Giải Bảy
922
318
370
Giải Sáu
1636
4610
8977
8394
2125
5076
8933
9652
8589
Giải Năm
3576
0018
3167
Giải Tư
85644
68894
09144
44040
04670
70638
92636
87263
79988
96881
10739
56991
15845
17178
87131
81108
08792
88766
76410
74289
53826
Giải Ba
49345
27373
24103
58801
83303
78179
Giải Nhì
67603
37236
69464
Giải Nhất
12347
26228
68997
Đặc Biệt
203649
578495
479004
Xổ Số Miền Trung
Giải
Khánh Hòa
Đà Nẵng
Giải Tám
07
35
Giải Bảy
043
678
Giải Sáu
3016
1887
1983
1574
4984
6022
Giải Năm
2307
5767
Giải Tư
72175
23412
90076
15311
53934
89420
68512
75023
10802
25302
11923
03462
53268
26717
Giải Ba
15567
85488
60459
46165
Giải Nhì
14837
96422
Giải Nhất
00392
87078
Đặc Biệt
732501
765097
Xổ Số Miền Bắc
Mã Đặc Biệt:
8YF - 12YF - 11YF - 13YF - 14YF - 5YF
Đặc Biệt
27450
Giải Nhất
93235
Giải Nhì
58678
36197
Giải Ba
99892
05641
12842
76202
30699
35985
Giải Tư
2820
8638
4633
3830
Giải Năm
5845
2265
7001
1726
3945
0109
Giải Sáu
933
001
877
Giải Bảy
60
94
00
26
VIETLOTT
Kết quả xổ số Vietlott Keno kì quay
#
276815
ngày
8/4/2026
07
08
12
15
23
27
28
31
32
34
35
40
41
44
50
52
54
57
63
75
"""


class VisibleTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        cleaned = re.sub(r"\s+", " ", data).strip()
        if cleaned:
            self.parts.append(cleaned)


def chunked(values: list[str], size: int) -> list[list[str]]:
    return [values[index : index + size] for index in range(0, len(values), size)]


def normalize_number(value: str) -> str:
    return re.sub(r"\D", "", value)


def parse_date_to_iso(value: str) -> str:
    match = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if not match:
        raise ValueError(f"Could not parse draw date from: {value}")
    day, month, year = match.groups()
    return f"{year}-{int(month):02d}-{int(day):02d}"


def find_line(lines: list[str], exact: str) -> int:
    for index, line in enumerate(lines):
        if line == exact:
            return index
    return -1


def consume_number_tokens(lines: list[str], start_index: int, count: int) -> tuple[list[str], int]:
    numbers: list[str] = []
    index = start_index
    while index < len(lines) and len(numbers) < count:
        token = normalize_number(lines[index])
        if token:
            numbers.append(token)
        index += 1
    if len(numbers) != count:
        raise ValueError(f"Expected {count} numbers, received {len(numbers)}")
    return numbers, index


def parse_multi_station_region(
    lines: list[str],
    region_label: str,
    next_label: str,
) -> dict[str, Any]:
    start = find_line(lines, region_label)
    end = find_line(lines, next_label)
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"Could not locate {region_label}")

    section = lines[start + 1 : end]
    index = 0
    if index < len(section) and section[index] == "Giải":
        index += 1

    prize_labels = set(SOUTH_CENTRAL_PRIZE_COUNTS)
    station_names: list[str] = []
    while index < len(section) and section[index] not in prize_labels:
        station_names.append(section[index])
        index += 1

    if not station_names:
        raise ValueError(f"No stations found for {region_label}")

    station_results = {name: [] for name in station_names}
    for prize_name, count_per_station in SOUTH_CENTRAL_PRIZE_COUNTS.items():
        if index >= len(section) or section[index] != prize_name:
            raise ValueError(f"Missing prize {prize_name} in {region_label}")
        index += 1
        total_numbers = count_per_station * len(station_names)
        prize_numbers, index = consume_number_tokens(section, index, total_numbers)
        grouped = chunked(prize_numbers, count_per_station)
        for station_name, numbers in zip(station_names, grouped, strict=True):
            station_results[station_name].append({"prize": prize_name, "numbers": numbers})

    return {
        "label": region_label,
        "stations": [
            {"name": station_name, "results": station_results[station_name]}
            for station_name in station_names
        ],
    }


def parse_north_region(lines: list[str]) -> dict[str, Any]:
    start = find_line(lines, "Xổ Số Miền Bắc")
    end = find_line(lines, "VIETLOTT")
    if start == -1:
        raise ValueError("Could not locate Xổ Số Miền Bắc")
    if end == -1:
        end = len(lines)

    section = lines[start + 1 : end]
    index = 0
    special_codes: list[str] = []

    if index < len(section) and section[index].startswith("Mã Đặc Biệt"):
        index += 1
        code_parts: list[str] = []
        while index < len(section) and section[index] not in NORTH_PRIZE_COUNTS:
            code_parts.append(section[index])
            index += 1
        special_codes = re.findall(r"[A-Z0-9]{2,}", " ".join(code_parts))

    results: list[dict[str, Any]] = []
    for prize_name, count in NORTH_PRIZE_COUNTS.items():
        if index >= len(section) or section[index] != prize_name:
            raise ValueError(f"Missing prize {prize_name} in Xổ Số Miền Bắc")
        index += 1
        prize_numbers, index = consume_number_tokens(section, index, count)
        results.append({"prize": prize_name, "numbers": prize_numbers})

    return {
        "label": "Xổ Số Miền Bắc",
        "special_codes": special_codes,
        "results": results,
    }


def parse_keno(lines: list[str]) -> dict[str, Any] | None:
    marker = "Kết quả xổ số Vietlott Keno kì quay"
    start = find_line(lines, marker)
    if start == -1:
        return None

    index = start + 1
    draw_id = ""
    draw_date = ""
    numbers: list[str] = []

    while index < len(lines) and len(numbers) < 20:
        token = lines[index]
        if token == "#" and index + 1 < len(lines):
            draw_id = normalize_number(lines[index + 1])
            index += 2
            continue
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", token):
            draw_date = parse_date_to_iso(token)
        normalized = normalize_number(token)
        if re.fullmatch(r"\d{2}", normalized):
            numbers.append(normalized)
        index += 1

    if len(numbers) != 20:
        return None

    return {
        "name": "Keno",
        "draw_id": draw_id,
        "draw_date": draw_date,
        "numbers": numbers,
    }


def parse_draw_from_lines(lines: list[str], source: str, provider: str) -> dict[str, Any]:
    draw_date = ""
    for line in lines:
        if re.search(r"\d{1,2}/\d{1,2}/\d{4}", line):
            draw_date = parse_date_to_iso(line)
            break
    if not draw_date:
        raise ValueError("Could not find draw date in feed")

    south = parse_multi_station_region(lines, "Xổ Số Miền Nam", "Xổ Số Miền Trung")
    central = parse_multi_station_region(lines, "Xổ Số Miền Trung", "Xổ Số Miền Bắc")
    north = parse_north_region(lines)
    keno = parse_keno(lines)

    return {
        "draw_date": draw_date,
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "provider": provider,
        "traditional": {
            "south": south,
            "central": central,
            "north": north,
        },
        "vietlott": {"keno": keno},
    }


def fetch_visible_lines(url: str) -> list[str]:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        html = response.read().decode(charset, "ignore")
    parser = VisibleTextExtractor()
    parser.feed(html)
    return parser.parts


def load_sample_draw() -> dict[str, Any]:
    sample_lines = [line.strip() for line in SAMPLE_VISIBLE_TEXT.splitlines() if line.strip()]
    return parse_draw_from_lines(sample_lines, source="sample", provider="embedded sample")


SAMPLE_DRAW = load_sample_draw()


def iter_winning_numbers(draw: dict[str, Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []

    north = draw["traditional"]["north"]
    for result in north["results"]:
        for number in result["numbers"]:
            items.append(
                {
                    "region": "Miền Bắc",
                    "station": "Miền Bắc",
                    "prize": result["prize"],
                    "number": number,
                }
            )

    for region_name, region_key in (("Miền Trung", "central"), ("Miền Nam", "south")):
        region = draw["traditional"][region_key]
        for station in region["stations"]:
            for result in station["results"]:
                for number in result["numbers"]:
                    items.append(
                        {
                            "region": region_name,
                            "station": station["name"],
                            "prize": result["prize"],
                            "number": number,
                        }
                    )

    keno = draw.get("vietlott", {}).get("keno")
    if keno:
        for number in keno["numbers"]:
            items.append(
                {
                    "region": "Vietlott",
                    "station": "Keno",
                    "prize": "Keno",
                    "number": number,
                }
            )

    return items


def match_number(watch_number: str, actual_number: str) -> tuple[bool, str]:
    if len(watch_number) > len(actual_number):
        return False, ""
    if len(watch_number) == len(actual_number):
        return watch_number == actual_number, "exact"
    return actual_number.endswith(watch_number), "suffix"


def find_hits(draw: dict[str, Any], watch_number: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for item in iter_winning_numbers(draw):
        matched, match_type = match_number(watch_number, item["number"])
        if matched:
            results.append(
                {
                    "watch_number": watch_number,
                    "matched_number": item["number"],
                    "match_type": match_type,
                    "region": item["region"],
                    "station": item["station"],
                    "prize": item["prize"],
                    "draw_date": draw["draw_date"],
                }
            )
    return results


def build_special_summary(draw: dict[str, Any]) -> list[dict[str, str]]:
    summary: list[dict[str, str]] = []
    north_special = draw["traditional"]["north"]["results"][0]["numbers"][0]
    summary.append({"label": "Miền Bắc", "number": north_special})

    for region_key in ("central", "south"):
        for station in draw["traditional"][region_key]["stations"]:
            special = next(result for result in station["results"] if result["prize"] == "Đặc Biệt")
            summary.append({"label": station["name"], "number": special["numbers"][0]})
    return summary


def build_history_cards(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for draw in history[:7]:
        cards.append(
            {
                "draw_date": draw["draw_date"],
                "source": draw["source"],
                "specials": build_special_summary(draw),
            }
        )
    return cards


def parse_clock(value: str) -> tuple[int, int]:
    hour_text, minute_text = value.split(":")
    return int(hour_text), int(minute_text)


def build_region_schedule(active_draw: dict[str, Any]) -> dict[str, Any]:
    now_dt = datetime.now()
    today = now_dt.strftime("%Y-%m-%d")
    current_clock = now_dt.hour * 60 + now_dt.minute
    regions: list[dict[str, Any]] = []
    next_region: dict[str, Any] | None = None

    for region_key in ("south", "central", "north"):
        meta = REGION_RELEASE_TIMES[region_key]
        hour, minute = parse_clock(meta["time"])
        release_dt = now_dt.replace(hour=hour, minute=minute, second=0, microsecond=0)
        release_clock = hour * 60 + minute
        cutoff_clock = release_clock + meta["window_minutes"]

        if current_clock < release_clock:
            status = "ជិតមកដល់"
        elif current_clock <= cutoff_clock:
            status = "កំពុងចេញ"
        else:
            status = "បានចេញហើយ"

        stations: list[str]
        if region_key == "north":
            stations = ["Miền Bắc"]
        else:
            stations = [station["name"] for station in active_draw["traditional"][region_key]["stations"]]

        region_info = {
            "key": region_key,
            "label": meta["label"],
            "release_time": meta["time"],
            "status": status,
            "stations": stations,
            "draw_date": active_draw["draw_date"],
        }
        regions.append(region_info)

        if release_dt >= now_dt and next_region is None:
            next_region = {
                "label": meta["label"],
                "time": meta["time"],
                "stations": stations,
                "date": today,
            }

    start_hour, start_minute = parse_clock(KENO_SCHEDULE["start"])
    end_hour, end_minute = parse_clock(KENO_SCHEDULE["end"])
    start_dt = now_dt.replace(hour=start_hour, minute=start_minute, second=0, microsecond=0)
    end_dt = now_dt.replace(hour=end_hour, minute=end_minute, second=0, microsecond=0)

    if now_dt < start_dt:
        next_keno_dt = start_dt
        keno_status = "មិនទាន់ចាប់ផ្តើម"
    elif now_dt > end_dt:
        next_keno_dt = start_dt + timedelta(days=1)
        keno_status = "បិទសម្រាប់ថ្ងៃនេះ"
    else:
        minutes_since_start = int((now_dt - start_dt).total_seconds() // 60)
        remainder = minutes_since_start % KENO_SCHEDULE["interval_minutes"]
        wait_minutes = 0 if remainder == 0 else KENO_SCHEDULE["interval_minutes"] - remainder
        next_keno_dt = now_dt + timedelta(minutes=wait_minutes)
        next_keno_dt = next_keno_dt.replace(second=0, microsecond=0)
        if next_keno_dt > end_dt:
            next_keno_dt = start_dt + timedelta(days=1)
            keno_status = "បិទសម្រាប់ថ្ងៃនេះ"
        else:
            keno_status = "កំពុងបើកជុំរៀងរាល់ 10 នាទី"

    return {
        "timezone": "ICT (UTC+7)",
        "regions": regions,
        "keno": {
            "label": KENO_SCHEDULE["label"],
            "window": f"{KENO_SCHEDULE['start']} - {KENO_SCHEDULE['end']}",
            "interval_minutes": KENO_SCHEDULE["interval_minutes"],
            "status": keno_status,
            "next_round": next_keno_dt.strftime("%Y-%m-%d %H:%M"),
        },
        "next_region_draw": next_region,
    }


def build_station_time_summary(active_draw: dict[str, Any], schedule: dict[str, Any]) -> list[dict[str, Any]]:
    release_times = {item["key"]: item["release_time"] for item in schedule["regions"]}
    summaries: list[dict[str, Any]] = []

    north = active_draw["traditional"]["north"]
    north_special = next(result for result in north["results"] if result["prize"] == "Đặc Biệt")["numbers"][0]
    north_first = next(result for result in north["results"] if result["prize"] == "Giải Nhất")["numbers"][0]
    summaries.append(
        {
            "region_key": "north",
            "time": release_times.get("north", "18:15"),
            "region": "Miền Bắc",
            "station": "Miền Bắc",
            "special": north_special,
            "first_prize": north_first,
            "results_count": sum(len(result["numbers"]) for result in north["results"]),
            "popular_in_cambodia": False,
        }
    )

    followed_names = {item["name"] for item in CAMBODIA_FOLLOWED_STATIONS}
    for region_key, region_name in (("central", "Miền Trung"), ("south", "Miền Nam")):
        region = active_draw["traditional"][region_key]
        release_time = release_times.get(region_key, "")
        for station in region["stations"]:
            special = next(result for result in station["results"] if result["prize"] == "Đặc Biệt")["numbers"][0]
            first_prize = next(result for result in station["results"] if result["prize"] == "Giải Nhất")["numbers"][0]
            summaries.append(
                {
                    "region_key": region_key,
                    "time": release_time,
                    "region": region_name,
                    "station": station["name"],
                    "special": special,
                    "first_prize": first_prize,
                    "results_count": sum(len(result["numbers"]) for result in station["results"]),
                    "popular_in_cambodia": station["name"] in followed_names,
                }
            )

    summaries.sort(key=lambda item: (item["time"], item["region"], item["station"]))
    return summaries


def build_weekly_schedule() -> dict[str, Any]:
    today_weekday = datetime.now().weekday()
    rows = []
    for item in WEEKLY_LOTTERY_SCHEDULE:
        rows.append(
            {
                "label": item["label"],
                "is_today": item["weekday"] == today_weekday,
                "north_time": REGION_RELEASE_TIMES["north"]["time"],
                "central_time": REGION_RELEASE_TIMES["central"]["time"],
                "south_time": REGION_RELEASE_TIMES["south"]["time"],
                "north": item["north"],
                "central": item["central"],
                "south": item["south"],
            }
        )

    return {
        "title": "តារាងម៉ោងតាមថ្ងៃចន្ទ-អាទិត្យ",
        "today_label": WEEKDAY_LABELS_KM[today_weekday],
        "rows": rows,
    }


def build_daily_time_overview() -> dict[str, Any]:
    now_dt = datetime.now()
    current_minutes = now_dt.hour * 60 + now_dt.minute
    slots = []

    # Hourly checkpoints so users can quickly see what happens at 10:00, 11:00, etc.
    for hour in range(6, 22):
        minute = 0
        label = f"{hour:02d}:{minute:02d}"
        activities = ["Keno"]
        notes = ["មានជុំ Keno រៀងរាល់ 10 នាទី"]
        slots.append(
            {
                "time": label,
                "activities": activities,
                "notes": notes,
                "is_current_hour": hour == now_dt.hour,
                "is_key_draw": False,
            }
        )

    # Exact traditional draw times.
    exact_rows = [
        ("16:15", ["Miền Nam", "Keno"], ["ចេញឆ្នោតប្រពៃណី Miền Nam", "Keno នៅតែបន្ត"]),
        ("17:15", ["Miền Trung", "Keno"], ["ចេញឆ្នោតប្រពៃណី Miền Trung", "Keno នៅតែបន្ត"]),
        ("18:15", ["Miền Bắc", "Keno"], ["ចេញឆ្នោតប្រពៃណី Miền Bắc", "Keno នៅតែបន្ត"]),
        ("21:55", ["Keno"], ["ជុំ Keno ចុងក្រោយប្រចាំថ្ងៃ"]),
    ]

    for label, activities, notes in exact_rows:
        hour, minute = parse_clock(label)
        slots.append(
            {
                "time": label,
                "activities": activities,
                "notes": notes,
                "is_current_hour": current_minutes >= (hour * 60) and current_minutes < (hour * 60 + 60),
                "is_key_draw": True,
            }
        )

    slots.sort(key=lambda item: parse_clock(item["time"]))
    return {
        "title": "តារាងគ្រប់ម៉ោងប្រចាំថ្ងៃ",
        "current_time": now_dt.strftime("%H:%M"),
        "rows": slots,
    }


def build_cambodia_station_focus(active_draw: dict[str, Any], schedule: dict[str, Any]) -> dict[str, Any]:
    release_times = {item["key"]: item["release_time"] for item in schedule["regions"]}
    active_station_lookup: dict[str, dict[str, Any]] = {}
    for region_key, region_name in (("south", "Miền Nam"), ("central", "Miền Trung")):
        release_time = release_times.get(region_key, "")
        for station in active_draw["traditional"][region_key]["stations"]:
            special = next(result for result in station["results"] if result["prize"] == "Đặc Biệt")["numbers"][0]
            active_station_lookup[station["name"]] = {
                "time": release_time,
                "region": region_name,
                "special": special,
            }

    items = []
    for station in CAMBODIA_FOLLOWED_STATIONS:
        active = active_station_lookup.get(station["name"])
        items.append(
            {
                "name": station["name"],
                "region": station["region"],
                "reason": station["reason"],
                "evidence": station["evidence"],
                "is_active_today": active is not None,
                "today_time": active["time"] if active else "មិនមានក្នុងជុំថ្ងៃនេះ",
                "today_special": active["special"] if active else "",
            }
        )

    return {
        "title": "ស្ថានីគេតាមញឹកញាប់នៅកម្ពុជា",
        "disclaimer": "បញ្ជីនេះជាការរៀបចំតាមការតាមដានជាទូទៅនៅកម្ពុជា និងការសន្និដ្ឋានពីខ្សែ miền Nam/តំបន់ជិតខាង មិនមែនជាចំណាត់ថ្នាក់ផ្លូវការទេ។",
        "items": items,
    }


def build_live_meta(summary: dict[str, Any], schedule: dict[str, Any]) -> dict[str, Any]:
    now_dt = datetime.now()
    today = now_dt.strftime("%Y-%m-%d")
    has_today_results = summary.get("draw_date") == today
    active_regions = [item for item in schedule["regions"] if item["status"] == "កំពុងចេញ"]
    is_keno_live = schedule["keno"]["status"] == "កំពុងបើកជុំរៀងរាល់ 10 នាទី"
    is_live_window = has_today_results and bool(active_regions)
    refresh_seconds = 20 if is_live_window else 60

    try:
        fetched_at = datetime.fromisoformat(summary["fetched_at"])
        seconds_since_refresh = max(0, int((now_dt - fetched_at).total_seconds()))
    except ValueError:
        seconds_since_refresh = 0

    next_event_label = ""
    next_event_time = ""
    if active_regions:
        next_event_label = active_regions[0]["label"]
        next_event_time = active_regions[0]["release_time"]
    elif schedule.get("next_region_draw"):
        next_event_label = schedule["next_region_draw"]["label"]
        next_event_time = schedule["next_region_draw"]["time"]
    else:
        next_event_label = schedule["keno"]["label"]
        next_event_time = schedule["keno"]["next_round"]

    if is_live_window:
        status_text = "LIVE ផ្ទាល់"
    elif not has_today_results:
        status_text = "លទ្ធផលចុងក្រោយ"
    elif is_keno_live:
        status_text = "Keno កំពុងដំណើរការ"
    else:
        status_text = "តាមដានស្វ័យប្រវត្តិ"

    return {
        "is_live_window": is_live_window,
        "has_today_results": has_today_results,
        "auto_refresh_seconds": refresh_seconds,
        "seconds_since_refresh": seconds_since_refresh,
        "next_event_label": next_event_label,
        "next_event_time": next_event_time,
        "status_text": status_text,
        "live_regions": [item["label"] for item in active_regions],
        "keno_live": is_keno_live,
        "server_time": now_dt.strftime("%Y-%m-%d %H:%M:%S"),
    }


def build_accuracy(summary: dict[str, Any], active_draw: dict[str, Any], live_meta: dict[str, Any]) -> dict[str, Any]:
    now_dt = datetime.now()
    today = now_dt.strftime("%Y-%m-%d")
    traditional_date = summary.get("draw_date") or ""
    keno = active_draw.get("vietlott", {}).get("keno") or {}
    keno_date = keno.get("draw_date") or ""

    def compute_age_days(iso_date: str) -> int | None:
        if not iso_date:
            return None
        try:
            return (now_dt.date() - datetime.fromisoformat(iso_date).date()).days
        except ValueError:
            return None

    traditional_age_days = compute_age_days(traditional_date)
    keno_age_days = compute_age_days(keno_date)
    traditional_is_today = traditional_date == today
    keno_is_today = keno_date == today

    if traditional_is_today and keno_is_today:
        level = "ok"
        headline = "ទិន្នន័យស្មើថ្ងៃបច្ចុប្បន្ន"
        body = "Traditional និង Keno សុទ្ធតែត្រូវនឹងថ្ងៃនេះ។ អ្នកអាចតាមដានផ្ទាល់បានដោយមិនបារម្ភពីថ្ងៃខុស។"
    elif not traditional_is_today and keno_is_today:
        level = "warn"
        headline = "Traditional មិនទាន់ update សម្រាប់ថ្ងៃនេះ"
        body = (
            f"ថ្ងៃនេះគឺ {today} ប៉ុន្តែ traditional feed កំពុងបង្ហាញ {traditional_date}។ "
            "Keno នៅតែជាថ្ងៃនេះ ដូច្នេះសូមកុំលាយថ្ងៃទាំងពីរ។"
        )
    else:
        level = "warn"
        headline = "ប្រភពទិន្នន័យត្រូវពិនិត្យកាលបរិច្ឆេទមុនមើល"
        body = (
            f"Traditional date = {traditional_date or 'N/A'} និង Keno date = {keno_date or 'N/A'}។ "
            "សូមមើលថ្ងៃលទ្ធផលមុនពេលយកទៅប្រើ។"
        )

    return {
        "today": today,
        "traditional_date": traditional_date,
        "traditional_is_today": traditional_is_today,
        "traditional_age_days": traditional_age_days,
        "traditional_status": "ត្រូវនឹងថ្ងៃនេះ" if traditional_is_today else "លទ្ធផលចុងក្រោយ",
        "keno_date": keno_date,
        "keno_is_today": keno_is_today,
        "keno_age_days": keno_age_days,
        "keno_status": "ត្រូវនឹងថ្ងៃនេះ" if keno_is_today else "មិនទាន់ស្មើថ្ងៃនេះ",
        "fetched_at": summary.get("fetched_at", ""),
        "source": summary.get("source", ""),
        "provider": summary.get("provider", ""),
        "live_status": live_meta.get("status_text", ""),
        "seconds_since_refresh": live_meta.get("seconds_since_refresh", 0),
        "banner_level": level,
        "banner_title": headline,
        "banner_body": body,
    }


def build_prediction(history: list[dict[str, Any]]) -> dict[str, Any]:
    if not history:
        return {
            "disclaimer": "មិនទាន់មានទិន្នន័យគ្រប់គ្រាន់សម្រាប់បង្កើតតម្រុយ។",
            "hot_tails": [],
            "reverse_tails": [],
            "neighbor_tails": [],
            "modeled_tails": [],
            "hot_triples": [],
            "neighbor_triplets": [],
            "modeled_triplets": [],
        }

    prize_weights = {
        "Đặc Biệt": 6.0,
        "Giải Nhất": 3.2,
        "Giải Nhì": 2.4,
        "Giải Ba": 1.8,
        "Giải Tư": 1.4,
        "Giải Năm": 1.3,
        "Giải Sáu": 1.2,
        "Giải Bảy": 1.1,
        "Giải Tám": 1.0,
        "Keno": 0.9,
    }

    tail_scores: dict[str, float] = {}
    head_scores: dict[str, float] = {}
    last_scores: dict[str, float] = {}
    triple_scores: dict[str, float] = {}
    hundreds_scores: dict[str, float] = {}
    tens_scores: dict[str, float] = {}
    ones_scores: dict[str, float] = {}

    latest_specials = build_special_summary(history[0])
    latest_special_triplets = [item["number"][-3:].zfill(3) for item in latest_specials]
    for draw_index, draw in enumerate(history):
        recency_weight = max(0.75, 1.8 - (draw_index * 0.12))
        for item in iter_winning_numbers(draw):
            normalized_number = item["number"]
            number = normalized_number.zfill(2)
            triple = normalized_number.zfill(3)[-3:]
            tail = number[-2:]
            prize_weight = prize_weights.get(item["prize"], 1.0)
            score = recency_weight * prize_weight
            tail_scores[tail] = tail_scores.get(tail, 0.0) + score
            head_scores[tail[0]] = head_scores.get(tail[0], 0.0) + score
            last_scores[tail[1]] = last_scores.get(tail[1], 0.0) + score
            if len(normalized_number) >= 3:
                triple_scores[triple] = triple_scores.get(triple, 0.0) + score
                hundreds_scores[triple[0]] = hundreds_scores.get(triple[0], 0.0) + score
                tens_scores[triple[1]] = tens_scores.get(triple[1], 0.0) + score
                ones_scores[triple[2]] = ones_scores.get(triple[2], 0.0) + score

    hot_tails = [
        {
            "tail": tail,
            "count": round(score, 1),
            "reason": f"មានពិន្ទុខ្ពស់ពីទិន្នន័យថ្មី និង prize ធំៗ ({round(score, 1)} ពិន្ទុ)",
        }
        for tail, score in sorted(tail_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:6]
    ]

    reverse_tails = []
    seen_reverse: set[str] = set()
    for item in hot_tails:
        reversed_tail = item["tail"][::-1]
        if reversed_tail in seen_reverse:
            continue
        seen_reverse.add(reversed_tail)
        reverse_tails.append(
            {
                "tail": reversed_tail,
                "reason": f"បញ្ច្រាសពី tail ក្តៅ {item['tail']}",
            }
        )

    neighbor_tails = []
    seen_neighbor: set[str] = set()
    for item in latest_specials[:4]:
        base = int(item["number"][-2:])
        for offset in (-2, -1, 1, 2):
            candidate = f"{(base + offset) % 100:02d}"
            if candidate in seen_neighbor:
                continue
            seen_neighbor.add(candidate)
            neighbor_tails.append(
                {
                    "tail": candidate,
                    "reason": f"ជិត tail {item['number'][-2:]} ពី {item['label']}",
                }
            )

    top_heads = sorted(head_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:4]
    top_lasts = sorted(last_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:4]
    modeled_candidates: list[dict[str, Any]] = []
    seen_modeled: set[str] = set()
    latest_tail_set = {item["number"][-2:] for item in latest_specials}
    for head_digit, head_score in top_heads:
        for last_digit, last_score in top_lasts:
            tail = f"{head_digit}{last_digit}"
            if tail in seen_modeled:
                continue
            seen_modeled.add(tail)
            score = head_score + last_score + (tail_scores.get(tail, 0.0) * 0.9)
            if tail in latest_tail_set:
                score += 1.5
            if tail[::-1] in latest_tail_set:
                score += 0.8
            modeled_candidates.append(
                {
                    "tail": tail,
                    "score": round(score, 1),
                    "reason": "ផ្សំពីខ្ទង់ដើម និងខ្ទង់ចុងដែលកើតញឹកញាប់បំផុត",
                }
            )

    modeled_tails = sorted(modeled_candidates, key=lambda item: (-item["score"], item["tail"]))[:6]

    hot_triples = [
        {
            "tail": triple,
            "count": round(score, 1),
            "reason": f"3 ខ្ទង់នេះមានពិន្ទុខ្ពស់ពីទិន្នន័យថ្មី ({round(score, 1)} ពិន្ទុ)",
        }
        for triple, score in sorted(triple_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:6]
    ]

    neighbor_triplets = []
    seen_triplets: set[str] = set()
    for triple in latest_special_triplets[:4]:
        base = int(triple)
        for offset in (-2, -1, 1, 2):
            candidate = f"{(base + offset) % 1000:03d}"
            if candidate in seen_triplets:
                continue
            seen_triplets.add(candidate)
            neighbor_triplets.append(
                {
                    "tail": candidate,
                    "reason": f"ជិតលេខពិសេស 3 ខ្ទង់ {triple}",
                }
            )

    top_hundreds = sorted(hundreds_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:4]
    top_tens = sorted(tens_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:4]
    top_ones = sorted(ones_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:4]
    modeled_triplet_candidates: list[dict[str, Any]] = []
    seen_modeled_triplets: set[str] = set()
    latest_triplet_set = set(latest_special_triplets)
    for hundred_digit, hundred_score in top_hundreds:
        for ten_digit, ten_score in top_tens:
            for one_digit, one_score in top_ones:
                triple = f"{hundred_digit}{ten_digit}{one_digit}"
                if triple in seen_modeled_triplets:
                    continue
                seen_modeled_triplets.add(triple)
                score = hundred_score + ten_score + one_score + (triple_scores.get(triple, 0.0) * 0.9)
                if triple in latest_triplet_set:
                    score += 1.8
                if triple[-2:] in latest_tail_set:
                    score += 0.9
                modeled_triplet_candidates.append(
                    {
                        "tail": triple,
                        "score": round(score, 1),
                        "reason": "ផ្សំពីខ្ទង់រយ ខ្ទង់ដប់ និងខ្ទង់ឯកដែលកើតញឹកញាប់",
                    }
                )

    modeled_triplets = sorted(
        modeled_triplet_candidates,
        key=lambda item: (-item["score"], item["tail"]),
    )[:6]

    return {
        "disclaimer": "តម្រុយនេះគណនាពីប្រវត្តិដែលបាន cache ទុក, ទម្ងន់តាម prize, និងទិន្នន័យថ្មីបំផុតប៉ុណ្ណោះ។ វាជា hint មើលនិន្នាការ មិនមែនជាការធានាលទ្ធផលឡើយ។",
        "hot_tails": hot_tails,
        "reverse_tails": reverse_tails[:6],
        "neighbor_tails": neighbor_tails[:8],
        "modeled_tails": modeled_tails,
        "hot_triples": hot_triples,
        "neighbor_triplets": neighbor_triplets[:8],
        "modeled_triplets": modeled_triplets,
    }
def build_stats(history: list[dict[str, Any]], watchlist: list[str]) -> dict[str, Any]:
    tail_counts: dict[str, int] = {}
    for draw in history:
        for item in build_special_summary(draw):
            tail = item["number"][-2:]
            tail_counts[tail] = tail_counts.get(tail, 0) + 1

    hottest_tails = [
        {"tail": tail, "count": count}
        for tail, count in sorted(tail_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:8]
    ]

    watch_totals: list[dict[str, Any]] = []
    for watch_number in watchlist:
        hit_count = sum(len(find_hits(draw, watch_number)) for draw in history)
        watch_totals.append({"number": watch_number, "hits": hit_count})

    return {
        "days_tracked": len(history),
        "special_tail_frequency": hottest_tails,
        "watchlist_totals": watch_totals,
        "prediction": build_prediction(history),
    }


def build_next_round_pick(schedule: dict[str, Any], prediction: dict[str, Any]) -> dict[str, Any]:
    now_dt = datetime.now()
    candidates: list[dict[str, Any]] = []

    next_region = schedule.get("next_region_draw")
    if next_region:
        region_dt = datetime.strptime(f"{next_region['date']} {next_region['time']}", "%Y-%m-%d %H:%M")
        candidates.append(
            {
                "when": region_dt,
                "round_label": next_region["label"],
                "round_time": next_region["time"],
                "round_date": next_region["date"],
                "stations": next_region.get("stations", []),
            }
        )

    keno = schedule.get("keno", {})
    keno_next = keno.get("next_round")
    if keno_next:
        keno_dt = datetime.strptime(keno_next, "%Y-%m-%d %H:%M")
        candidates.append(
            {
                "when": keno_dt,
                "round_label": keno.get("label", "Vietlott Keno"),
                "round_time": keno_dt.strftime("%H:%M"),
                "round_date": keno_dt.strftime("%Y-%m-%d"),
                "stations": [],
            }
        )

    if not candidates:
        return {
            "available": False,
            "round_label": None,
            "round_time": None,
            "round_date": None,
            "stations": [],
            "minutes_until": None,
            "tail": None,
            "tail_reason": "",
            "triple": None,
            "triple_reason": "",
            "disclaimer": "មិនទាន់មានជុំបន្ទាប់សម្រាប់ថ្ងៃនេះទេ។",
        }

    pick_round = min(candidates, key=lambda item: item["when"])
    minutes_until = max(0, int((pick_round["when"] - now_dt).total_seconds() // 60))

    hot_tails = prediction.get("hot_tails") or []
    hot_triples = prediction.get("hot_triples") or []
    top_tail = hot_tails[0] if hot_tails else None
    top_triple = hot_triples[0] if hot_triples else None

    return {
        "available": True,
        "round_label": pick_round["round_label"],
        "round_time": pick_round["round_time"],
        "round_date": pick_round["round_date"],
        "stations": pick_round["stations"],
        "minutes_until": minutes_until,
        "tail": top_tail["tail"] if top_tail else None,
        "tail_reason": top_tail["reason"] if top_tail else "មិនទាន់មានទិន្នន័យគ្រប់គ្រាន់។",
        "triple": top_triple["tail"] if top_triple else None,
        "triple_reason": top_triple["reason"] if top_triple else "មិនទាន់មានទិន្នន័យគ្រប់គ្រាន់។",
        "disclaimer": "លេខស្នើនេះគណនាពីស្ថិតិប្រវត្តិតែប៉ុណ្ណោះ មិនមែនជាការធានាលទ្ធផលឆ្នោតឡើយ។ លេងដោយប្រុងប្រយ័ត្ន។",
    }


def build_posts(
    active_draw: dict[str, Any],
    stats: dict[str, Any],
    watchlist: list[str],
    schedule: dict[str, Any],
) -> list[dict[str, str]]:
    prediction = stats["prediction"]
    posts: list[dict[str, str]] = []

    hot_tails = ", ".join(item["tail"] for item in prediction["hot_tails"][:3]) or "មិនទាន់មាន"
    modeled_tails = ", ".join(item["tail"] for item in prediction["modeled_tails"][:3]) or "មិនទាន់មាន"
    hot_triples = ", ".join(item["tail"] for item in prediction["hot_triples"][:3]) or "មិនទាន់មាន"
    modeled_triplets = ", ".join(item["tail"] for item in prediction["modeled_triplets"][:3]) or "មិនទាន់មាន"
    posts.append(
        {
            "title": "បុស្ត៍តម្រុយខ្លាំងបំផុត",
            "tag": "តម្រុយ",
            "body": f"Tail 2 ខ្ទង់ក្តៅគឺ {hot_tails}។ លេខ 3 ខ្ទង់ក្តៅគឺ {hot_triples}។ candidate ដែល model ជ្រើសបន្ថែមគឺ {modeled_tails} និង {modeled_triplets}។",
        }
    )

    next_region = schedule.get("next_region_draw")
    if next_region:
        stations = " • ".join(next_region["stations"])
        body = f"ជុំតំបន់បន្ទាប់គឺ {next_region['label']} ម៉ោង {next_region['time']} (ICT) ជាមួយ {stations}។"
    else:
        body = "ជុំតំបន់សំខាន់ៗសម្រាប់ថ្ងៃនេះបានចេញរួចហើយ។ អ្នកអាចតាម Keno ជុំបន្ទាប់បាន។"
    posts.append({"title": "បុស្ត៍ម៉ោងគួរតាមដាន", "tag": "ម៉ោងចេញ", "body": body})

    if watchlist:
        best_watch = max(stats["watchlist_totals"], key=lambda item: item["hits"], default=None)
        if best_watch:
            body = f"ក្នុងលេខតាមដានរបស់អ្នក លេខ {best_watch['number']} មានប្រវត្តិត្រូវ {best_watch['hits']} ដង នៅក្នុង cache បច្ចុប្បន្ន។"
        else:
            body = "បានបន្ថែមលេខតាមដានរួចហើយ ប៉ុន្តែមិនទាន់មានស្ថិតិគ្រប់គ្រាន់សម្រាប់សរុបទេ។"
    else:
        body = "អ្នកមិនទាន់បន្ថែមលេខតាមដានទេ។ សាកបន្ថែមលេខ 2 ខ្ទង់ ឬ 3 ខ្ទង់ពី hot tails, hot triples ឬ modeled candidates ដើម្បីឲ្យ app ជួយដាក់សញ្ញា match។"
    posts.append({"title": "បុស្ត៍លេខតាមដាន", "tag": "Watchlist", "body": body})

    posts.append(
        {
            "title": "បុស្ត៍សរុបថ្ងៃនេះ",
            "tag": "សង្ខេប",
            "body": f"លទ្ធផលដែលកំពុងបង្ហាញគឺថ្ងៃទី {active_draw['draw_date']} ហើយប្រភពទិន្នន័យគឺ {active_draw['source']}។ {prediction['disclaimer']}",
        }
    )
    return posts


class LotteryTrackerApp:
    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path
        self.lock = threading.Lock()
        self.state = self._load_state()

    def _default_state(self) -> dict[str, Any]:
        sample = deepcopy(SAMPLE_DRAW)
        return {
            "version": 1,
            "watchlist": [],
            "history": [sample],
            "active_draw": sample,
            "last_fetch_error": None,
        }

    def _load_state(self) -> dict[str, Any]:
        if not self.state_path.exists():
            state = self._default_state()
            self._save_state(state)
            return state

        try:
            with self.state_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            data = self._default_state()
            self._save_state(data)
            return data

        if not isinstance(data, dict):
            data = self._default_state()
        data.setdefault("watchlist", [])
        data.setdefault("history", [deepcopy(SAMPLE_DRAW)])
        data.setdefault("active_draw", deepcopy(data["history"][0]))
        data.setdefault("last_fetch_error", None)
        self._save_state(data)
        return data

    def _save_state(self, state: dict[str, Any] | None = None) -> None:
        payload = state or self.state
        with self.state_path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

    def refresh_data(self) -> dict[str, Any]:
        error_text: str | None = None
        draw: dict[str, Any] | None = None

        try:
            lines = fetch_visible_lines(DATA_URL)
            draw = parse_draw_from_lines(lines, source="live", provider=DATA_URL)
        except Exception as exc:
            error_text = str(exc)

        with self.lock:
            if draw is None:
                self.state["last_fetch_error"] = error_text
                self._save_state()
                return self.state["active_draw"]

            history = self.state["history"]
            replaced = False
            for index, existing in enumerate(history):
                if existing["draw_date"] == draw["draw_date"]:
                    history[index] = draw
                    replaced = True
                    break
            if not replaced:
                history.insert(0, draw)

            history.sort(key=lambda item: item["draw_date"], reverse=True)
            self.state["history"] = history[:MAX_HISTORY]
            self.state["active_draw"] = draw
            self.state["last_fetch_error"] = None
            self._save_state()
            return draw

    def add_watch_number(self, raw_number: str) -> list[str]:
        number = normalize_number(raw_number)
        if not number:
            raise ValueError("លេខតាមដានត្រូវមានតែលេខ")
        if len(number) > 6:
            raise ValueError("លេខតាមដានគួរតែមានចន្លោះពី 1 ដល់ 6 ខ្ទង់")

        with self.lock:
            watchlist = self.state["watchlist"]
            if number not in watchlist:
                watchlist.append(number)
                watchlist.sort(key=lambda value: (len(value), value))
                self._save_state()
            return list(watchlist)

    def remove_watch_number(self, raw_number: str) -> list[str]:
        number = normalize_number(raw_number)
        with self.lock:
            self.state["watchlist"] = [
                item for item in self.state["watchlist"] if item != number
            ]
            self._save_state()
            return list(self.state["watchlist"])

    def build_dashboard(self) -> dict[str, Any]:
        with self.lock:
            active_draw = deepcopy(self.state["active_draw"])
            history = deepcopy(self.state["history"])
            watchlist = list(self.state["watchlist"])
            last_fetch_error = self.state.get("last_fetch_error")

        watch_hits: list[dict[str, Any]] = []
        for watch_number in watchlist:
            watch_hits.extend(find_hits(active_draw, watch_number))

        watch_hits.sort(
            key=lambda item: (
                item["watch_number"],
                item["region"],
                item["station"],
                item["prize"],
                item["matched_number"],
            )
        )

        summary = {
            "draw_date": active_draw["draw_date"],
            "fetched_at": active_draw["fetched_at"],
            "source": active_draw["source"],
            "provider": active_draw["provider"],
            "watch_count": len(watchlist),
            "today_hit_count": len(watch_hits),
            "days_cached": len(history),
        }
        stats = build_stats(history, watchlist)
        schedule = build_region_schedule(active_draw)
        next_round_pick = build_next_round_pick(schedule, stats["prediction"])
        station_time_summary = build_station_time_summary(active_draw, schedule)
        weekly_schedule = build_weekly_schedule()
        daily_time_overview = build_daily_time_overview()
        cambodia_focus = build_cambodia_station_focus(active_draw, schedule)
        live_meta = build_live_meta(summary, schedule)
        accuracy = build_accuracy(summary, active_draw, live_meta)

        return {
            "app_title": APP_TITLE,
            "summary": summary,
            "watchlist": watchlist,
            "watch_hits": watch_hits,
            "active_draw": active_draw,
            "history": build_history_cards(history),
            "stats": stats,
            "schedule": schedule,
            "next_round_pick": next_round_pick,
            "weekly_schedule": weekly_schedule,
            "daily_time_overview": daily_time_overview,
            "station_time_summary": station_time_summary,
            "cambodia_focus": cambodia_focus,
            "live_meta": live_meta,
            "accuracy": accuracy,
            "posts": build_posts(active_draw, stats, watchlist, schedule),
            "last_fetch_error": last_fetch_error,
        }


INDEX_HTML = """<!DOCTYPE html>
<html lang="km">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>កម្មវិធីតាមដានឆ្នោតវៀតណាម</title>
  <style>
    :root{--bg:#07111f;--bg-soft:#0d1b31;--panel:#101d33;--panel-2:#162743;--panel-3:#1a3155;--ink:#f4f7fb;--muted:#9db0ca;--line:rgba(162,188,226,.16);--accent:#ff6b2c;--accent-2:#ffd166;--cyan:#39d0ff;--success:#3ad29f;--danger:#ff505f;--shadow:0 20px 55px rgba(0,0,0,.28)}
    *{box-sizing:border-box}
    body{margin:0;font-family:"Trebuchet MS","Segoe UI",sans-serif;color:var(--ink);background:
      radial-gradient(circle at top left,rgba(57,208,255,.14),transparent 24%),
      radial-gradient(circle at top right,rgba(255,107,44,.18),transparent 26%),
      linear-gradient(180deg,#07111f 0%,#0a1426 38%,#0d1a2e 100%);
      min-height:100vh;overflow-x:hidden}
    .shell{max-width:1340px;margin:0 auto;padding:24px 18px 42px}
    .panel{background:linear-gradient(180deg,rgba(17,31,53,.94),rgba(10,20,36,.96));border:1px solid var(--line);border-radius:24px;box-shadow:var(--shadow);backdrop-filter:blur(12px)}
    .broadcast-stage,.control-panel,.metrics > *, .stack > article{opacity:0;transform:translateY(18px) scale(.985)}
    body.dashboard-ready .broadcast-stage{animation:stageIn .6s cubic-bezier(.22,1,.36,1) forwards}
    body.dashboard-ready .control-panel{animation:stageIn .6s .08s cubic-bezier(.22,1,.36,1) forwards}
    body.dashboard-ready .metrics > *{animation:fadeLift .55s cubic-bezier(.22,1,.36,1) forwards}
    body.dashboard-ready .metrics > *:nth-child(1){animation-delay:.12s}
    body.dashboard-ready .metrics > *:nth-child(2){animation-delay:.18s}
    body.dashboard-ready .metrics > *:nth-child(3){animation-delay:.24s}
    body.dashboard-ready .metrics > *:nth-child(4){animation-delay:.30s}
    body.dashboard-ready .stack > article{animation:fadeLift .55s cubic-bezier(.22,1,.36,1) forwards}
    body.dashboard-ready .stack > article:nth-child(1){animation-delay:.18s}
    body.dashboard-ready .stack > article:nth-child(2){animation-delay:.24s}
    body.dashboard-ready .stack > article:nth-child(3){animation-delay:.30s}
    body.dashboard-ready .stack > article:nth-child(4){animation-delay:.36s}
    body.dashboard-ready .stack > article:nth-child(5){animation-delay:.42s}
    body.dashboard-ready .stack > article:nth-child(6){animation-delay:.48s}
    body.dashboard-ready .stack > article:nth-child(7){animation-delay:.54s}
    body.dashboard-ready .stack > article:nth-child(8){animation-delay:.60s}
    @keyframes stageIn{from{opacity:0;transform:translateY(22px) scale(.98)}to{opacity:1;transform:translateY(0) scale(1)}}
    @keyframes fadeLift{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}
    .broadcast-stage{position:relative;overflow:hidden;margin-bottom:16px;padding:16px;background:
      linear-gradient(135deg,rgba(8,20,40,.98),rgba(16,35,68,.98)),
      radial-gradient(circle at center,rgba(255,209,102,.12),transparent 50%);
      border:1px solid rgba(255,209,102,.28);border-radius:30px;box-shadow:0 24px 64px rgba(0,0,0,.38)}
    .broadcast-stage:before{content:"";position:absolute;inset:0;background:
      linear-gradient(90deg,transparent,rgba(255,255,255,.04),transparent);
      pointer-events:none}
    .broadcast-top{display:grid;grid-template-columns:1.1fr 1.75fr 1fr;gap:14px;align-items:center;margin-bottom:14px}
    .broadcast-clock,.broadcast-date{font-family:Georgia,"Times New Roman",serif;font-size:clamp(30px,4vw,58px);font-weight:900;color:#fff;text-shadow:0 10px 24px rgba(0,0,0,.36)}
    .broadcast-clock{text-align:left;white-space:nowrap}
    .broadcast-date{text-align:right;white-space:nowrap}
    .clock-main{display:inline-block;letter-spacing:.03em}
    .clock-meridiem{display:inline-block;margin-left:10px;font-size:.44em;text-transform:uppercase;color:var(--accent-2);vertical-align:middle;letter-spacing:.08em}
    .broadcast-title-wrap{display:flex;justify-content:center}
    .broadcast-title-stack{display:grid;gap:8px;justify-items:center;width:min(100%,620px)}
    .broadcast-kicker{display:inline-flex;align-items:center;gap:8px;padding:6px 14px;border-radius:999px;background:rgba(57,208,255,.12);border:1px solid rgba(57,208,255,.25);color:#9de7ff;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase}
    .broadcast-title{width:100%;padding:14px 28px;border-radius:18px;background:linear-gradient(180deg,#ff7a31 0%,#f44336 100%);border:2px solid rgba(255,209,102,.68);color:#fffdf5;font-size:clamp(22px,2.3vw,36px);font-weight:900;text-align:center;box-shadow:0 16px 32px rgba(244,67,54,.25)}
    .broadcast-subtitle{color:#c5d4ea;font-size:13px;text-align:center;line-height:1.45;max-width:520px}
    .broadcast-body{display:grid;grid-template-columns:1.55fr .82fr;gap:16px;align-items:start}
    .broadcast-board{background:linear-gradient(180deg,#f7fafc,#edf3f9);border:2px solid rgba(255,107,44,.65);border-radius:18px;overflow:hidden;box-shadow:inset 0 0 0 2px rgba(255,255,255,.35)}
    .broadcast-grid{display:grid;grid-template-columns:74px repeat(3,minmax(0,1fr))}
    .broadcast-cell{padding:6px 6px;border-right:1px solid rgba(16,35,68,.16);border-bottom:1px solid rgba(16,35,68,.16);text-align:center;font-weight:800;color:#10213b;display:flex;align-items:center;justify-content:center;min-height:48px}
    .broadcast-cell:last-child{border-right:0}
    .broadcast-label{background:linear-gradient(180deg,#173159,#112646);color:#eff8ff;font-size:15px;letter-spacing:.04em}
    .broadcast-header{background:linear-gradient(180deg,#fffdfb,#eaf0f8);font-size:15px;color:#233f67;min-height:54px}
    .broadcast-prize{background:#fbfdff}
    .broadcast-prize-special{background:linear-gradient(180deg,#fff3e7,#fff9f1)}
    .broadcast-number-stack{display:grid;justify-items:center;gap:2px;width:100%;line-height:1.02}
    .broadcast-number-stack.dense{gap:1px}
    .broadcast-num-big{font-size:27px;color:#d52f1d}
    .broadcast-num-normal{font-size:17px;color:#12233f}
    .broadcast-num-small{font-size:14px;color:#243755}
    .broadcast-num-special{font-size:22px;color:#ca2c1d}
    .broadcast-live-tag{display:inline-flex;align-items:center;justify-content:center;min-width:44px;padding:4px 8px;border-radius:999px;background:linear-gradient(180deg,#ff4a5d,#dc2430);color:#fff;font-size:11px;font-weight:900;letter-spacing:.08em;box-shadow:0 6px 16px rgba(220,36,48,.28)}
    .broadcast-side{display:grid;gap:12px}
    .summary-panel{padding:14px;border-radius:22px;background:linear-gradient(180deg,rgba(12,30,58,.92),rgba(12,24,43,.95));border:1px solid rgba(255,209,102,.18)}
    .summary-headline{display:flex;justify-content:space-between;gap:12px;align-items:flex-end;margin-bottom:12px}
    .summary-title{font-size:18px;font-weight:900;color:#fff}
    .summary-caption{font-size:12px;color:#97acd0}
    .summary-box{display:grid;grid-template-columns:.88fr 1.15fr 1.15fr;gap:8px;align-items:stretch}
    .summary-label{display:flex;align-items:center;justify-content:center;padding:14px 10px;border-radius:14px;background:linear-gradient(180deg,#173159 0%,#102342 100%);border:1px solid rgba(255,209,102,.28);color:#f3f8ff;font-size:clamp(15px,1.2vw,19px);font-weight:900;text-align:center}
    .summary-value{display:flex;align-items:center;justify-content:center;min-height:90px;border-radius:16px;background:linear-gradient(180deg,#ffffff,#f6f7fb);border:2px solid rgba(18,33,59,.14);color:#ee3726;font-size:clamp(36px,4vw,66px);font-weight:900;line-height:1;box-shadow:inset 0 -6px 14px rgba(12,30,58,.06)}
    .summary-note{padding:14px 14px;border-radius:16px;background:linear-gradient(180deg,rgba(24,46,83,.96),rgba(14,29,52,.96));border:1px solid rgba(57,208,255,.14);color:#d7e7fb;font-size:13px;line-height:1.55}
    .keno-live-panel{padding:14px;border-radius:22px;background:linear-gradient(180deg,rgba(11,33,58,.92),rgba(8,22,40,.96));border:1px solid rgba(57,208,255,.16)}
    .keno-live-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-end;margin-bottom:12px}
    .keno-live-title{font-size:18px;font-weight:900;color:#fff}
    .keno-live-sub{font-size:12px;color:#9fc6de}
    .keno-live-meta{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
    .keno-live-badge{display:inline-flex;align-items:center;padding:6px 10px;border-radius:999px;background:rgba(57,208,255,.12);border:1px solid rgba(57,208,255,.18);color:#c8f6ff;font-size:12px;font-weight:800}
    .control-panel{padding:18px 20px;margin-bottom:16px}
    .control-layout{display:grid;grid-template-columns:1.2fr .95fr;gap:14px;align-items:start}
    .control-actions{display:grid;gap:12px}
    .control-meta{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
    .control-stat{padding:14px 14px 16px;border-radius:18px;background:linear-gradient(180deg,rgba(19,38,66,.88),rgba(12,26,46,.95));border:1px solid rgba(255,255,255,.06)}
    .control-stat span{display:block;margin-bottom:8px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#89a0c4}
    .control-stat strong{display:block;font-size:16px;color:#fff}
    .row{display:flex;gap:10px;flex-wrap:wrap}
    button,input{font:inherit}
    .primary,.ghost{border:0;border-radius:999px;padding:12px 18px;cursor:pointer;transition:transform .14s ease,box-shadow .14s ease}
    .primary{background:linear-gradient(135deg,var(--accent),#ff8756);color:#fff;box-shadow:0 12px 22px rgba(255,107,44,.22)}
    .ghost{background:rgba(57,208,255,.08);color:#b7efff;border:1px solid rgba(57,208,255,.18)}
    .primary:hover,.ghost:hover{transform:translateY(-1px);box-shadow:0 10px 20px rgba(0,0,0,.18)}
    .status{font-size:13px;color:#9fb5d8;line-height:1.5}
    .warn{color:#ff9d7f;font-weight:700}
    .live-strip{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
    .live-badge{display:inline-flex;align-items:center;gap:8px;padding:9px 12px;border-radius:999px;background:rgba(255,107,44,.1);border:1px solid rgba(255,107,44,.14);color:#ffcfbe;font-size:12px;font-weight:800}
    .live-dot{width:9px;height:9px;border-radius:50%;background:#ff5c66;box-shadow:0 0 0 0 rgba(255,92,102,.4);animation:pulse 1.4s infinite}
    .live-soft{background:rgba(57,208,255,.08);border-color:rgba(57,208,255,.12);color:#b8f1ff}
    @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(255,92,102,.45)}70%{box-shadow:0 0 0 10px rgba(255,92,102,0)}100%{box-shadow:0 0 0 0 rgba(255,92,102,0)}}
    .metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:16px}
    .metric{padding:20px;min-height:130px;background:
      linear-gradient(180deg,rgba(16,29,51,.98),rgba(11,22,39,.98)),
      radial-gradient(circle at top right,rgba(57,208,255,.1),transparent 40%)}
    .metric-label{font-size:11px;text-transform:uppercase;letter-spacing:.14em;color:#88a2c7;margin-bottom:12px}
    .metric-value{font-size:clamp(22px,4vw,34px);font-weight:900;margin-bottom:10px;color:#ffffff}
    .metric-note{font-size:14px;color:#a9bdd9;line-height:1.5}
    .grid{display:grid;grid-template-columns:.92fr 1.48fr;gap:16px;align-items:start}
    .stack{display:grid;gap:16px}
    .card-head{padding:20px 20px 0}
    .card-title{margin:0;font-size:22px;font-family:Georgia,"Times New Roman",serif;color:#fff}
    .card-sub{margin:6px 0 0;color:#91a5c3;font-size:13px}
    .card-body{padding:16px 20px 20px}
    .watch-form{display:flex;gap:10px;margin-bottom:14px}
    .watch-form input{flex:1;min-width:0;padding:13px 14px;border-radius:16px;border:1px solid rgba(255,255,255,.08);background:rgba(255,255,255,.04);color:#fff}
    .pill-list{display:flex;flex-wrap:wrap;gap:10px}
    .pill{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border-radius:999px;background:rgba(255,107,44,.08);border:1px solid rgba(255,107,44,.14);color:#ffe0d0}
    .pill button{border:0;background:transparent;color:#ff9b78;padding:0;cursor:pointer;font-weight:700}
    .empty,.box{padding:14px 16px;border-radius:16px;border:1px solid rgba(255,255,255,.06);background:rgba(255,255,255,.03);line-height:1.6;color:#a6b8d2}
    .list{display:grid;gap:12px}
    .hit,.history-card,.summary-card,.board,.station{background:linear-gradient(180deg,rgba(15,29,51,.92),rgba(10,21,38,.96));border:1px solid rgba(255,255,255,.06);box-shadow:none}
    .hit{padding:14px;border-radius:18px}
    .hit strong{color:#ffb494}
    .boards{display:grid;gap:16px}
    .board{border-radius:22px;padding:16px;transition:transform .18s ease,border-color .18s ease}
    .board:hover{transform:translateY(-2px);border-color:rgba(57,208,255,.18)}
    .board-head{display:flex;justify-content:space-between;gap:12px;align-items:baseline;margin-bottom:12px}
    .board-head h3{margin:0;font-size:20px;font-family:Georgia,"Times New Roman",serif;color:#fff}
    .board-meta{font-size:13px;color:#8ea4c6}
    .station-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
    .station{border-radius:20px;padding:16px}
    .station-name{font-size:17px;font-weight:900;margin:0;color:#fff}
    .station-top{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;margin-bottom:14px}
    .station-chip{display:inline-flex;align-items:center;padding:4px 9px;border-radius:999px;background:rgba(57,208,255,.1);border:1px solid rgba(57,208,255,.14);color:#aeeeff;font-size:11px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}
    .prize-grid{display:grid;gap:10px}
    .prize-card{padding:12px;border-radius:16px;background:linear-gradient(180deg,rgba(255,255,255,.045),rgba(255,255,255,.02));border:1px solid rgba(255,255,255,.06);transition:transform .18s ease,border-color .18s ease,background .18s ease}
    .prize-card:hover{transform:translateY(-1px);border-color:rgba(255,209,102,.18);background:linear-gradient(180deg,rgba(255,255,255,.065),rgba(255,255,255,.025))}
    .prize-card.highlight{background:linear-gradient(180deg,rgba(255,107,44,.14),rgba(255,107,44,.06));border-color:rgba(255,107,44,.18)}
    .prize-head{display:flex;justify-content:space-between;gap:8px;align-items:center;margin-bottom:8px}
    .prize-label{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#8fa8ca;font-weight:800}
    .prize-count{font-size:11px;color:#7fcfeb}
    .prize-values{display:flex;flex-wrap:wrap;gap:8px}
    .prize-ball{display:inline-flex;align-items:center;justify-content:center;padding:7px 10px;border-radius:999px;background:rgba(255,255,255,.06);color:#f4f8ff;font-weight:800;font-size:13px;min-width:52px}
    .prize-card.highlight .prize-ball{background:rgba(255,255,255,.88);color:#d73d27}
    .history-card{padding:14px;border-radius:18px}
    .history-date{font-weight:800;margin-bottom:8px;color:#fff}
    .history-lines{display:grid;gap:6px;color:#aac0dc;font-size:14px}
    .schedule-row{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;padding:12px 0;border-top:1px dashed rgba(255,255,255,.08)}
    .schedule-row:first-child{border-top:0;padding-top:0}
    .schedule-time{font-weight:800;color:#ffd166}
    .schedule-meta{font-size:13px;color:#9db2d0;text-align:right}
    .weekly-panel{margin-bottom:16px;padding:18px 20px}
    .weekly-panel-head{display:flex;justify-content:space-between;gap:14px;align-items:flex-end;margin-bottom:14px}
    .weekly-panel-title{margin:0;font-size:22px;font-family:Georgia,"Times New Roman",serif;color:#fff}
    .weekly-panel-sub{margin:6px 0 0;color:#93a8c9;font-size:13px}
    .weekly-table-wrap{overflow:auto;border-radius:20px;border:1px solid rgba(255,255,255,.06);background:linear-gradient(180deg,rgba(14,28,49,.92),rgba(10,20,36,.96))}
    .weekly-table{width:100%;min-width:980px;border-collapse:separate;border-spacing:0;color:#dce7f6}
    .weekly-table th,.weekly-table td{padding:14px 12px;vertical-align:top;border-bottom:1px solid rgba(255,255,255,.06)}
    .weekly-table thead th{position:sticky;top:0;background:linear-gradient(180deg,#132947,#10213b);font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#c6d7f0;text-align:left;z-index:1}
    .weekly-table tbody tr:last-child td{border-bottom:0}
    .weekly-table tbody tr.today-row td{background:linear-gradient(180deg,rgba(255,209,102,.10),rgba(255,209,102,.04))}
    .weekly-day{min-width:148px}
    .weekly-day-name{font-weight:900;color:#fff;font-size:15px;margin-bottom:8px}
    .weekly-day-meta{display:flex;gap:8px;flex-wrap:wrap}
    .weekly-tag{display:inline-flex;align-items:center;padding:4px 8px;border-radius:999px;background:rgba(255,209,102,.12);color:#ffe3a0;font-size:11px;font-weight:800}
    .region-head{display:inline-flex;align-items:center;padding:6px 10px;border-radius:999px;font-size:11px;font-weight:900;letter-spacing:.08em}
    .region-south{background:rgba(255,107,44,.14);color:#ffc7ac}
    .region-central{background:rgba(57,208,255,.14);color:#b8f2ff}
    .region-north{background:rgba(58,210,159,.14);color:#bdf6e3}
    .weekly-time{display:block;margin-bottom:8px;font-weight:900;color:#ffd166;font-size:14px}
    .weekly-stations{display:flex;flex-wrap:wrap;gap:8px}
    .weekly-station-chip{display:inline-flex;align-items:center;padding:6px 10px;border-radius:999px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.06);font-size:12px;color:#eef5ff}
    .weekly-col-south{box-shadow:inset 1px 0 0 rgba(255,107,44,.10)}
    .weekly-col-central{box-shadow:inset 1px 0 0 rgba(57,208,255,.10)}
    .weekly-col-north{box-shadow:inset 1px 0 0 rgba(58,210,159,.10)}
    .timeline-panel{margin-bottom:16px;padding:18px 20px}
    .timeline-table-wrap{overflow:auto;border-radius:20px;border:1px solid rgba(255,255,255,.06);background:linear-gradient(180deg,rgba(14,28,49,.92),rgba(10,20,36,.96))}
    .timeline-table{width:100%;min-width:760px;border-collapse:separate;border-spacing:0;color:#dce7f6}
    .timeline-table th,.timeline-table td{padding:12px 12px;vertical-align:top;border-bottom:1px solid rgba(255,255,255,.06)}
    .timeline-table thead th{background:linear-gradient(180deg,#132947,#10213b);font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#c6d7f0;text-align:left}
    .timeline-table tbody tr:last-child td{border-bottom:0}
    .timeline-table tr.current-row td{background:linear-gradient(180deg,rgba(57,208,255,.10),rgba(57,208,255,.04))}
    .timeline-table tr.key-row td{background:linear-gradient(180deg,rgba(255,107,44,.08),rgba(255,107,44,.03))}
    .timeline-time{font-weight:900;color:#fff;white-space:nowrap}
    .timeline-badges{display:flex;flex-wrap:wrap;gap:8px}
    .timeline-badge{display:inline-flex;align-items:center;padding:6px 10px;border-radius:999px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.06);font-size:12px;font-weight:800}
    .timeline-badge.keno{color:#b8f2ff;border-color:rgba(57,208,255,.14)}
    .timeline-badge.south{color:#ffc7ac;border-color:rgba(255,107,44,.18)}
    .timeline-badge.central{color:#c8f8ff;border-color:rgba(57,208,255,.18)}
    .timeline-badge.north{color:#cbf8e8;border-color:rgba(58,210,159,.18)}
    .timeline-note{color:#a9bdd9;font-size:13px;line-height:1.55}
    .post-tag{display:inline-flex;align-items:center;padding:4px 10px;border-radius:999px;background:rgba(57,208,255,.1);color:#abf2ff;font-size:12px;font-weight:700;margin-bottom:8px}
    .post-body{font-size:14px;line-height:1.7;color:#b7c7dc}
    .focus-row{display:grid;gap:6px;padding:12px 0;border-top:1px dashed rgba(255,255,255,.08)}
    .focus-row:first-child{border-top:0;padding-top:0}
    .focus-badges{display:flex;gap:8px;flex-wrap:wrap}
    .mini-badge{display:inline-flex;align-items:center;padding:4px 8px;border-radius:999px;background:rgba(255,209,102,.1);color:#ffe3a0;font-size:12px;font-weight:700;border:1px solid rgba(255,209,102,.12)}
    .summary-grid{display:grid;gap:12px}
    .summary-card{padding:16px;border-radius:20px}
    .summary-top{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;margin-bottom:8px}
    .summary-station{font-weight:800;color:#fff}
    .summary-number{font-weight:900;color:#ffad87}
    .summary-actions,.station-actions{display:flex;align-items:center;gap:10px}
    .summary-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:12px}
    .summary-stat{padding:12px;border-radius:16px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.06)}
    .summary-stat span{display:block;margin-bottom:6px;font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:#8ca5c8}
    .summary-stat strong{display:block;font-size:24px;color:#fff}
    .hint-tail{display:inline-flex;align-items:center;justify-content:center;min-width:52px;padding:8px 12px;border-radius:999px;background:rgba(255,107,44,.12);color:#ffc3a7;font-weight:800;margin-right:8px}
    .hint-note{font-size:13px;color:#9fb4d2;line-height:1.55}
    .pick-panel{border:1px solid rgba(255,209,102,.35)}
    .pick-row{display:flex;flex-wrap:wrap;gap:16px;align-items:center}
    .pick-badge{display:flex;flex-direction:column;align-items:center;gap:6px;padding:14px 22px;border-radius:18px;background:linear-gradient(180deg,rgba(255,209,102,.16),rgba(255,107,44,.08));border:1px solid rgba(255,209,102,.3);min-width:120px}
    .pick-badge-label{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
    .pick-badge-value{font-size:40px;font-weight:900;color:var(--accent-2)}
    .pick-meta{flex:1;min-width:220px;display:flex;flex-direction:column;gap:6px;color:var(--muted);font-size:13px}
    .pick-meta strong{color:var(--ink)}
    .keno{display:flex;flex-wrap:wrap;gap:8px}
    .ball{min-width:42px;padding:10px 0;border-radius:999px;text-align:center;background:linear-gradient(135deg,rgba(57,208,255,.18),rgba(57,208,255,.28));color:#f4fdff;font-weight:900}
    .accuracy-banner{display:none;padding:18px 20px;border-radius:24px;border:1px solid rgba(255,255,255,.08);margin-top:14px}
    .accuracy-banner.warn{background:linear-gradient(180deg,rgba(104,40,22,.94),rgba(53,23,15,.98));border-color:rgba(255,140,92,.28)}
    .accuracy-banner.ok{background:linear-gradient(180deg,rgba(20,70,58,.94),rgba(11,38,31,.98));border-color:rgba(58,210,159,.24)}
    .accuracy-banner-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
    .accuracy-banner-title{font-size:20px;font-weight:900;color:#fff}
    .accuracy-banner-copy{font-size:14px;line-height:1.65;color:#d6e2f5;margin-top:6px}
    .accuracy-badge{display:inline-flex;align-items:center;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:900;letter-spacing:.08em;text-transform:uppercase}
    .accuracy-banner.warn .accuracy-badge{background:rgba(255,107,44,.15);color:#ffd0bf}
    .accuracy-banner.ok .accuracy-badge{background:rgba(58,210,159,.15);color:#c7ffeb}
    .accuracy-grid{display:none;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:14px}
    .accuracy-card{padding:16px 18px;border-radius:20px;background:linear-gradient(180deg,rgba(13,29,50,.94),rgba(10,19,35,.98));border:1px solid rgba(255,255,255,.07)}
    .accuracy-card span{display:block;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#8ca5c8;margin-bottom:8px}
    .accuracy-card strong{display:block;font-size:24px;color:#fff}
    .accuracy-card small{display:block;margin-top:8px;font-size:13px;line-height:1.55;color:#a7bddb}
    .explorer-panel{display:none;margin-top:14px}
    .explorer-controls{display:grid;grid-template-columns:minmax(180px,1.5fr) minmax(160px,.8fr) auto auto auto;gap:10px}
    .explorer-controls input,.explorer-controls select{width:100%;padding:13px 14px;border-radius:16px;border:1px solid rgba(255,255,255,.1);background:rgba(7,15,28,.78);color:#fff;outline:none}
    .explorer-controls input::placeholder{color:#7f95b6}
    .explorer-toggle.active{background:linear-gradient(135deg,var(--accent),#ff8756);color:#fff;border-color:transparent}
    .favorite-strip{margin-top:14px}
    .favorite-heading{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#8ea6c9;margin-bottom:10px}
    .favorite-meta{margin-top:10px}
    .station-favorite{width:38px;height:38px;border-radius:12px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.04);color:#8ea6c9;font-size:18px;font-weight:900;cursor:pointer}
    .station-favorite.is-active{background:linear-gradient(135deg,#ffd166,#ff9f1c);border-color:rgba(255,209,102,.25);color:#1f1300;box-shadow:0 12px 24px rgba(255,193,77,.2)}
    .station-favorite:hover{transform:translateY(-1px)}
    .station-empty{padding:18px;border-radius:18px;background:rgba(255,255,255,.04);border:1px dashed rgba(255,255,255,.1);color:#a7bddb}
    .toast-stack{position:fixed;right:18px;bottom:18px;display:flex;flex-direction:column;gap:10px;z-index:99;pointer-events:none}
    .toast{min-width:280px;max-width:360px;padding:14px 16px;border-radius:18px;background:linear-gradient(180deg,rgba(13,29,50,.96),rgba(10,20,36,.98));border:1px solid rgba(255,255,255,.08);box-shadow:0 18px 36px rgba(0,0,0,.28)}
    .toast strong{display:block;color:#fff;margin-bottom:6px}
    .toast div{font-size:13px;line-height:1.55;color:#bfd0e7}
    .toast.warn{border-color:rgba(255,107,44,.24)}
    .tabs{display:flex;gap:10px;flex-wrap:wrap}
    .tab-btn{border:0;border-radius:999px;padding:11px 16px;cursor:pointer;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);color:#bcd0ea;font-weight:800}
    .tab-btn.active{background:linear-gradient(135deg,var(--accent),#ff8756);color:#fff;box-shadow:0 12px 22px rgba(255,107,44,.18)}
    .detail-panel{display:none}
    .view-section{display:none}
    body[data-view="overview"] .section-overview{display:block}
    body[data-view="schedule"] .section-schedule{display:block}
    body[data-view="details"] .section-details{display:block}
    body[data-view="overview"] .grid{display:grid;grid-template-columns:1fr}
    body[data-view="overview"] .accuracy-grid.section-overview{display:grid}
    body[data-view="overview"] .accuracy-banner.section-overview{display:block}
    body[data-view="overview"] .explorer-panel.section-overview{display:block}
    body[data-view="details"] .grid{display:grid;grid-template-columns:.92fr 1.48fr}
    body[data-view="details"] .metrics{display:grid}
    body[data-view="details"] .accuracy-grid.section-details{display:grid}
    body[data-view="details"] .accuracy-banner.section-details{display:block}
    body[data-view="details"] .explorer-panel.section-details{display:block}
    body[data-view="details"] .detail-panel{display:block}
    .detail-note{font-size:12px;color:#8ea6c9}
    @media (max-width:1080px){.control-layout,.grid,.broadcast-body,.broadcast-top{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.control-meta{grid-template-columns:1fr 1fr 1fr}.accuracy-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.explorer-controls{grid-template-columns:1fr 1fr auto auto auto}}
    @media (max-width:980px){.shell{padding:16px 12px 30px}.broadcast-stage{padding:14px}.broadcast-grid{grid-template-columns:62px repeat(3,1fr)}.broadcast-cell{font-size:14px;padding:5px 3px;min-height:42px}.broadcast-header{font-size:13px;min-height:44px}.broadcast-label{font-size:13px}.broadcast-num-big{font-size:22px}.broadcast-num-normal{font-size:13px}.broadcast-num-small{font-size:12px}.broadcast-num-special{font-size:18px}.summary-value{font-size:42px;min-height:76px}.control-meta{grid-template-columns:1fr}.summary-stats{grid-template-columns:1fr}.station-grid{grid-template-columns:1fr}.weekly-panel{padding:16px}.weekly-table th,.weekly-table td{padding:12px 10px}.explorer-controls{grid-template-columns:1fr 1fr}.explorer-controls button{width:100%}}
    @media (max-width:720px){.shell{padding:12px 10px 24px}.broadcast-stage{border-radius:22px;padding:12px}.broadcast-title{padding:12px 18px;font-size:clamp(18px,5vw,24px)}.broadcast-kicker{font-size:10px;padding:5px 10px}.broadcast-subtitle{font-size:12px}.broadcast-clock,.broadcast-date{font-size:clamp(22px,8vw,36px)}.broadcast-body{gap:12px}.summary-panel,.summary-note,.control-panel,.metric,.board,.station,.summary-card,.history-card,.hit,.weekly-panel,.accuracy-card,.accuracy-banner,.toast{border-radius:18px}.summary-box{grid-template-columns:.82fr 1fr 1fr}.summary-label{padding:12px 8px;font-size:13px}.summary-value{min-height:68px;font-size:30px}.row{display:grid;grid-template-columns:1fr;gap:10px}.row > button{width:100%}.live-strip{gap:8px}.live-badge{width:100%;justify-content:flex-start}.metrics,.accuracy-grid{grid-template-columns:1fr}.metric{min-height:unset;padding:16px}.card-head{padding:16px 16px 0}.card-body{padding:14px 16px 16px}.watch-form{flex-direction:column}.watch-form input,.watch-form button{width:100%}.control-stat strong{font-size:14px}.prize-values{gap:6px}.prize-ball{min-width:46px;padding:6px 8px;font-size:12px}.weekly-panel-head{display:grid;gap:8px}.weekly-table{min-width:760px}.explorer-controls{grid-template-columns:1fr}.toast-stack{left:10px;right:10px;bottom:10px}}
    @media (max-width:560px){.broadcast-grid{grid-template-columns:48px repeat(3,1fr)}.broadcast-cell{min-height:36px}.broadcast-header{font-size:11px}.broadcast-label{font-size:11px}.broadcast-num-big{font-size:18px}.broadcast-num-normal{font-size:11px}.broadcast-num-small{font-size:10px}.broadcast-num-special{font-size:15px}.clock-meridiem{margin-left:6px}.station-actions{gap:8px}.station-favorite{width:34px;height:34px}}
    @media (prefers-reduced-motion: reduce){*,*::before,*::after{animation:none !important;transition:none !important}.broadcast-stage,.control-panel,.metrics > *, .stack > article{opacity:1;transform:none}}
  </style>
</head>
<body data-view="overview">
  <div class="shell">
    <section class="broadcast-stage">
      <div class="broadcast-top">
        <div class="broadcast-clock" id="broadcastClock">--:--:-- --</div>
        <div class="broadcast-title-wrap">
          <div class="broadcast-title-stack">
            <div class="broadcast-kicker" id="broadcastKicker">LOTTERY COMMAND CENTER</div>
            <div class="broadcast-title">ផ្សាយផ្ទាល់លទ្ធផលឆ្នោតវៀតណាម</div>
            <div class="broadcast-subtitle" id="broadcastSubtitle">កំពុងរៀបចំស្ថានភាព live និងលទ្ធផលចុងក្រោយ...</div>
          </div>
        </div>
        <div class="broadcast-date" id="broadcastDate">--/--/----</div>
      </div>
      <div class="broadcast-body">
        <div class="broadcast-board" id="broadcastBoard"></div>
        <div class="broadcast-side">
          <div class="summary-panel">
            <div class="summary-headline">
              <div>
                <div class="summary-title" id="broadcastSummaryTitle">សង្ខេបតម្រុយ</div>
                <div class="summary-caption" id="broadcastSummaryCaption">2 ខ្ទង់ និង 3 ខ្ទង់សំខាន់ៗ</div>
              </div>
            </div>
            <div id="broadcastSummary"></div>
          </div>
          <div class="keno-live-panel" id="kenoLivePanel">
            <div class="keno-live-head">
              <div>
                <div class="keno-live-title">Keno ថ្ងៃនេះ</div>
                <div class="keno-live-sub" id="kenoLiveSub">កំពុងរៀបចំជុំ Keno ប្រចាំថ្ងៃ...</div>
              </div>
            </div>
            <div class="keno-live-meta" id="kenoLiveMeta"></div>
            <div class="keno" id="kenoLiveBalls"></div>
          </div>
          <div class="summary-note" id="broadcastNote">កំពុងរៀបចំ live board...</div>
        </div>
      </div>
    </section>

    <section class="panel control-panel">
      <div class="control-layout">
        <div class="control-actions">
          <div class="row">
            <button class="primary" id="refreshBtn">ទាញទិន្នន័យថ្មី</button>
            <button class="ghost" id="toggleLiveBtn">បើក Live</button>
            <button class="ghost" id="reloadBtn">ផ្ទុកឡើងវិញ</button>
          </div>
          <div class="tabs">
            <button class="tab-btn active" data-view="overview" id="tabOverview">លទ្ធផល</button>
            <button class="tab-btn" data-view="schedule" id="tabSchedule">ម៉ោង</button>
            <button class="tab-btn" data-view="details" id="tabDetails">លម្អិត</button>
          </div>
          <div class="live-strip" id="liveStrip"></div>
          <div class="detail-note">ប្រើ tabs ខាងលើដើម្បីប្តូរពី `លទ្ធផល`, `ម៉ោង`, និង `លម្អិត` ដោយមិនឲ្យផ្ទាំងរញ៉េរញ៉ៃពេក។</div>
        </div>
        <div class="control-meta">
          <div class="control-stat"><span>ប្រភព</span><strong id="sourcePill">--</strong></div>
          <div class="control-stat"><span>snapshot</span><strong id="fetchedPill">--</strong></div>
          <div class="control-stat"><span>ថ្ងៃលទ្ធផល</span><strong id="drawDatePill">--</strong></div>
        </div>
      </div>
      <div class="status" id="statusLine">កំពុងរៀបចំផ្ទាំង...</div>
      <div class="status" id="errorLine"></div>
    </section>

    <section class="accuracy-banner view-section section-overview section-details" id="accuracyBanner"></section>

    <section class="accuracy-grid view-section section-overview section-details" id="accuracyPanel"></section>

    <section class="panel pick-panel view-section section-overview section-schedule" id="nextRoundPickPanel">
      <div class="card-head">
        <h2 class="card-title">លេខស្នើសម្រាប់ជុំក្រោយ</h2>
        <p class="card-sub" id="nextRoundPickSub">កំពុងគណនា...</p>
      </div>
      <div class="card-body">
        <div class="pick-row" id="nextRoundPickRow"></div>
        <div class="detail-note" id="nextRoundPickDisclaimer"></div>
      </div>
    </section>

    <section class="panel explorer-panel view-section section-overview section-details">
      <div class="card-head">
        <h2 class="card-title">ស្វែងរក / Filter / Alert</h2>
        <p class="card-sub">ស្វែងរកតាមស្ថានី ឬលេខ, pin ស្ថានីពេញចិត្ត, និងបើកការជូនដំណឹងពេលមាន snapshot ថ្មី ឬលេខតាមដានត្រូវ។</p>
      </div>
      <div class="card-body">
        <div class="explorer-controls">
          <input id="stationSearchInput" type="text" placeholder="ស្វែងរកស្ថានី ឬលេខ ឧ. Đồng Nai / 004" />
          <select id="regionFilterSelect">
            <option value="all">គ្រប់តំបន់</option>
            <option value="south">Miền Nam</option>
            <option value="central">Miền Trung</option>
            <option value="north">Miền Bắc</option>
          </select>
          <button class="ghost explorer-toggle" id="favoriteOnlyBtn" type="button">តែពេញចិត្ត</button>
          <button class="ghost" id="alertToggleBtn" type="button">បើក Alert</button>
          <button class="ghost" id="clearExplorerBtn" type="button">សម្អាត</button>
        </div>
        <div class="favorite-strip">
          <div class="favorite-heading">ស្ថានីពេញចិត្ត</div>
          <div class="pill-list" id="favoriteStationPills"></div>
          <div class="detail-note favorite-meta" id="filterSummary">កំពុងរៀបចំការស្វែងរក និងចម្រោះ...</div>
          <div class="detail-note" id="alertStatusNote">Alert មិនទាន់បើកទេ។</div>
        </div>
      </div>
    </section>

    <section class="panel weekly-panel view-section section-schedule">
      <div class="weekly-panel-head">
        <div>
          <h2 class="weekly-panel-title">តារាងម៉ោងតាមថ្ងៃចន្ទ-អាទិត្យ</h2>
          <p class="weekly-panel-sub">មើលតាមថ្ងៃមួយភ្លែតថា Miền Bắc, Miền Trung និង Miền Nam ចេញស្ថានីណាខ្លះ និងម៉ោងប៉ុន្មាន។</p>
        </div>
      </div>
      <div class="weekly-table-wrap" id="weeklyScheduleList"></div>
    </section>

    <section class="panel timeline-panel view-section section-schedule">
      <div class="weekly-panel-head">
        <div>
          <h2 class="weekly-panel-title">តារាងគ្រប់ម៉ោងប្រចាំថ្ងៃ</h2>
          <p class="weekly-panel-sub">មើលម៉ោងដូចជា 10:00, 11:00, 16:15, 17:15, 18:15 ថាមានអ្វីចេញខ្លះ។</p>
        </div>
      </div>
      <div class="timeline-table-wrap" id="dailyTimeList"></div>
    </section>

    <section class="metrics view-section section-details" id="metrics"></section>

    <section class="grid view-section section-overview section-details">
      <div class="stack">
        <article class="panel">
          <div class="card-head">
            <h2 class="card-title">លេខតាមដាន</h2>
            <p class="card-sub">បញ្ចូលពី 1 ដល់ 6 ខ្ទង់។ លេខខ្លីនឹងផ្គូផ្គងតាមពីរខ្ទង់ ឬចុងលេខ។</p>
          </div>
          <div class="card-body">
            <form class="watch-form" id="watchForm">
              <input id="watchInput" type="text" inputmode="numeric" placeholder="ឧទាហរណ៍: 68 ឬ 479004" />
              <button class="primary" type="submit">បន្ថែម</button>
            </form>
            <div class="pill-list" id="watchlist"></div>
          </div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">លេខត្រូវ</h2>
            <p class="card-sub">បង្ហាញលេខដែលផ្គូផ្គងក្នុងលទ្ធផលបច្ចុប្បន្ន។</p>
          </div>
          <div class="card-body"><div class="list" id="hitList"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">ប្រវត្តិលេខពិសេស</h2>
            <p class="card-sub">snapshot ដែលបានរក្សាទុកក្នុង cache នៅលើម៉ាស៊ីននេះ។</p>
          </div>
          <div class="card-body"><div class="list" id="historyList"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">ស្ថានីគេតាមញឹកញាប់នៅកម្ពុជា</h2>
            <p class="card-sub">បញ្ជីស្ថានីដែលអ្នកលេងខ្មែរតាមជាញឹកញាប់ ជាមួយស្ថានភាពសម្រាប់ថ្ងៃនេះ។</p>
          </div>
          <div class="card-body"><div class="list" id="cambodiaFocusList"></div></div>
        </article>

        <article class="panel">
          <div class="card-head">
            <h2 class="card-title">ម៉ោងចេញលទ្ធផល</h2>
            <p class="card-sub">ម៉ោងតាមដានសំខាន់ៗប្រចាំថ្ងៃ និងជុំបន្ទាប់ដែលគួរចាំមើល។</p>
          </div>
          <div class="card-body"><div class="list" id="scheduleList"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">កាទស្សទាយ / តម្រុយ</h2>
            <p class="card-sub">គណនាពីប្រវត្តិ tail លេខពិសេស ដើម្បីជួយមើលនិន្នាការ។</p>
          </div>
          <div class="card-body"><div class="list" id="predictionList"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">ស្ថិតិ</h2>
            <p class="card-sub">សង្ខេបលឿនៗពីទិន្នន័យដែលបានរក្សាទុក។</p>
          </div>
          <div class="card-body"><div class="list" id="statsList"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">បុស្ត៍ប្រចាំថ្ងៃ</h2>
            <p class="card-sub">សេចក្តីសង្ខេប និងចំណាំខ្លីៗដែល app បង្កើតពីទិន្នន័យបច្ចុប្បន្ន។</p>
          </div>
          <div class="card-body"><div class="list" id="postList"></div></div>
        </article>
      </div>

      <div class="stack">
        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">តារាងលទ្ធផលឆ្នោតប្រពៃណី</h2>
            <p class="card-sub">លទ្ធផល miền Bắc, miền Trung និង miền Nam សម្រាប់ថ្ងៃបច្ចុប្បន្ន។</p>
          </div>
          <div class="card-body"><div class="boards" id="boards"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">សង្ខេបតាមស្ថានី និងម៉ោង</h2>
            <p class="card-sub">មើលលេខពិសេស, លេខទី 1 និងម៉ោងចេញតាមស្ថានីក្នុងជុំថ្ងៃនេះ។</p>
          </div>
          <div class="card-body"><div class="summary-grid" id="stationSummaryList"></div></div>
        </article>

        <article class="panel detail-panel">
          <div class="card-head">
            <h2 class="card-title">Vietlott Keno</h2>
            <p class="card-sub">លទ្ធផល Keno ចុងក្រោយដែល parser ទាញបានពី feed ដូចគ្នា។</p>
          </div>
          <div class="card-body" id="kenoSection"></div>
        </article>
      </div>
    </section>
  </div>
  <div class="toast-stack" id="toastStack"></div>

  <script>
    const liveState = { enabled: true, timerId: null, countdownId: null, secondsLeft: 0, intervalSeconds: 60 };
    const uiState = {
      dashboardData: null,
      searchQuery: "",
      regionFilter: "all",
      favoritesOnly: false,
      favoriteStations: loadStoredList("favoriteStations"),
      alertsEnabled: loadStoredFlag("alertsEnabled", false),
      lastSnapshotSignature: "",
      lastWatchHitSignature: "",
      hasRenderedOnce: false
    };
    function escapeHtml(value){return String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;")}
    function setStatus(message,isWarning=false){const node=document.getElementById("statusLine");node.textContent=message;node.className=isWarning?"status warn":"status"}
    function setError(message){const node=document.getElementById("errorLine");node.textContent=message||"";node.className=message?"status warn":"status"}
    async function requestJson(url,options={}){const response=await fetch(url,{headers:{"Content-Type":"application/json"},...options});const payload=await response.json();if(!response.ok)throw new Error(payload.error||"Request failed");return payload}
    function wait(ms){return new Promise(resolve=>setTimeout(resolve,ms))}
    async function requestJsonWithRetry(url,options={},retryConfig={}){
      const attempts = retryConfig.attempts || 4;
      const delayMs = retryConfig.delayMs || 2500;
      let lastError = null;
      for(let attempt=1; attempt<=attempts; attempt++){
        try{
          return await requestJson(url,options);
        }catch(error){
          lastError = error;
          if(attempt >= attempts){ break; }
          if(retryConfig.onRetry){
            retryConfig.onRetry(attempt, error);
          }
          await wait(delayMs);
        }
      }
      throw lastError || new Error("Request failed");
    }
    function formatSourceLabel(value){return value==="live"?"ផ្ទាល់":value==="sample"?"គំរូ":"cache"}
    function formatMatchType(value){return value==="exact"?"ត្រូវពេញ":value==="suffix"?"ត្រូវចុងលេខ":value}
    function formatScheduleStatus(value){return value}
    function loadStoredList(key){try{const raw=localStorage.getItem(key);const parsed=raw?JSON.parse(raw):[];return Array.isArray(parsed)?parsed:[]}catch(error){return []}}
    function saveStoredList(key,items){localStorage.setItem(key,JSON.stringify(items))}
    function loadStoredFlag(key,fallback=false){try{const raw=localStorage.getItem(key);return raw===null?fallback:raw==="true"}catch(error){return fallback}}
    function saveStoredFlag(key,value){localStorage.setItem(key,String(Boolean(value)))}
    function normalizeStationKey(value){return String(value||"").trim().toLowerCase()}
    function favoriteStationSet(){return new Set(uiState.favoriteStations.map(normalizeStationKey))}
    function isFavoriteStation(name){return favoriteStationSet().has(normalizeStationKey(name))}
    function formatShortTimestamp(value){
      if(!value){ return "--"; }
      const normalized = value.replace(" ", "T");
      const dt = new Date(normalized);
      if(Number.isNaN(dt.getTime())){ return value; }
      let hour = dt.getHours();
      const minute = String(dt.getMinutes()).padStart(2, "0");
      const meridiem = hour >= 12 ? "PM" : "AM";
      hour = hour % 12 || 12;
      return `${String(hour).padStart(2, "0")}:${minute} ${meridiem}`;
    }

    function renderMetrics(summary){
      const cards=[
        {label:"ថ្ងៃចេញលទ្ធផល",value:formatDisplayDate(summary.draw_date),note:"ថ្ងៃដែលកំពុងបង្ហាញនៅលើផ្ទាំង"},
        {label:"ប្រភពទិន្នន័យ",value:formatSourceLabel(summary.source),note:summary.provider},
        {label:"លេខតាមដាន",value:String(summary.watch_count),note:`ត្រូវ ${summary.today_hit_count} ដង ក្នុងជុំបច្ចុប្បន្ន`},
        {label:"ថ្ងៃដែលបានរក្សាទុក",value:String(summary.days_cached),note:`បានថត snapshot ចុងក្រោយនៅ ${formatShortTimestamp(summary.fetched_at)}`}
      ];
      document.getElementById("metrics").innerHTML=cards.map(card=>`<article class="panel metric"><div class="metric-label">${escapeHtml(card.label)}</div><div class="metric-value">${escapeHtml(card.value)}</div><div class="metric-note">${escapeHtml(card.note)}</div></article>`).join("");
    }

    function renderControlMeta(summary){
      document.getElementById("sourcePill").textContent = formatSourceLabel(summary.source);
      document.getElementById("fetchedPill").textContent = formatShortTimestamp(summary.fetched_at);
      document.getElementById("drawDatePill").textContent = formatDisplayDate(summary.draw_date);
    }

    function updateToggleLiveButton(){
      const button = document.getElementById("toggleLiveBtn");
      button.textContent = liveState.enabled ? "ផ្អាក Live" : "បើក Live";
    }

    function updateViewTabs(){
      const view = document.body.dataset.view || "overview";
      document.querySelectorAll(".tab-btn[data-view]").forEach(button => {
        button.classList.toggle("active", button.dataset.view === view);
      });
    }

    function clearLiveTimers(){
      if(liveState.timerId){ clearInterval(liveState.timerId); liveState.timerId = null; }
      if(liveState.countdownId){ clearInterval(liveState.countdownId); liveState.countdownId = null; }
    }

    function startLiveTimers(intervalSeconds){
      clearLiveTimers();
      if(!liveState.enabled){ return; }
      liveState.intervalSeconds = intervalSeconds;
      liveState.secondsLeft = intervalSeconds;
      const paint = () => {
        const label = document.getElementById("liveCountdownLabel");
        if(label){
          label.textContent = `refresh ស្វ័យប្រវត្តិក្នុង ${liveState.secondsLeft} វិនាទី`;
        }
      };
      paint();
      liveState.countdownId = setInterval(() => {
        liveState.secondsLeft = Math.max(0, liveState.secondsLeft - 1);
        paint();
      }, 1000);
      liveState.timerId = setInterval(() => {
        refreshDashboard(true);
      }, intervalSeconds * 1000);
    }

    function renderLiveMeta(liveMeta){
      const node = document.getElementById("liveStrip");
      const badges = [];
      if(liveMeta.is_live_window){
        badges.push(`<div class="live-badge"><span class="live-dot"></span><span>${escapeHtml(liveMeta.status_text)}</span></div>`);
      }else{
        badges.push(`<div class="live-badge live-soft"><span>${escapeHtml(liveMeta.status_text)}</span></div>`);
      }
      if(!liveMeta.has_today_results){
        badges.push(`<div class="live-badge live-soft"><span>កំពុងរង់ចាំលទ្ធផលថ្មីសម្រាប់ថ្ងៃនេះ</span></div>`);
      }
      badges.push(`<div class="live-badge live-soft"><span>បន្ទាប់: ${escapeHtml(liveMeta.next_event_label)} · ${escapeHtml(liveMeta.next_event_time)}</span></div>`);
      badges.push(`<div class="live-badge live-soft"><span id="liveCountdownLabel">${liveState.enabled ? `refresh រៀងរាល់ ${escapeHtml(String(liveMeta.auto_refresh_seconds))} វិនាទី` : "auto refresh ផ្អាក"}</span></div>`);
      badges.push(`<div class="live-badge live-soft"><span>refresh មុន ${escapeHtml(String(liveMeta.seconds_since_refresh))} វិនាទី</span></div>`);
      node.innerHTML = badges.join("");
      updateToggleLiveButton();
      updateViewTabs();
    }

    function formatDisplayDate(isoDate){
      if(!isoDate || !isoDate.includes("-")){ return "--/--/----"; }
      return isoDate.split("-").reverse().join("/");
    }

    function extractDateFromTimestamp(value){
      if(!value){ return ""; }
      return String(value).split(" ")[0].split("T")[0];
    }

    function renderAccuracy(accuracy){
      const banner = document.getElementById("accuracyBanner");
      banner.className = `accuracy-banner view-section section-overview section-details ${accuracy.banner_level}`;
      banner.innerHTML = `
        <div class="accuracy-banner-head">
          <div>
            <div class="accuracy-banner-title">${escapeHtml(accuracy.banner_title)}</div>
            <div class="accuracy-banner-copy">${escapeHtml(accuracy.banner_body)}</div>
          </div>
          <div class="accuracy-badge">${escapeHtml(accuracy.banner_level === "ok" ? "OK" : "CHECK DATE")}</div>
        </div>
      `;

      const cards = [
        {
          label: "Traditional",
          value: formatDisplayDate(accuracy.traditional_date),
          note: `${accuracy.traditional_status} · ${accuracy.traditional_is_today ? "ថ្ងៃនេះ" : `${accuracy.traditional_age_days ?? "?"} ថ្ងៃមុន`}`
        },
        {
          label: "Keno",
          value: formatDisplayDate(accuracy.keno_date),
          note: `${accuracy.keno_status} · ${accuracy.keno_is_today ? "ថ្ងៃនេះ" : `${accuracy.keno_age_days ?? "?"} ថ្ងៃមុន`}`
        },
        {
          label: "Snapshot",
          value: formatShortTimestamp(accuracy.fetched_at),
          note: `refresh មុន ${accuracy.seconds_since_refresh} វិនាទី · ${escapeHtml(accuracy.live_status)}`
        },
        {
          label: "ប្រភព",
          value: formatSourceLabel(accuracy.source),
          note: accuracy.provider || "មិនមាន provider"
        }
      ];
      document.getElementById("accuracyPanel").innerHTML = cards.map(card => `
        <article class="accuracy-card">
          <span>${escapeHtml(card.label)}</span>
          <strong>${escapeHtml(card.value || "--")}</strong>
          <small>${escapeHtml(card.note)}</small>
        </article>
      `).join("");
    }

    function showToast(title, body, tone="info"){
      const stack = document.getElementById("toastStack");
      const item = document.createElement("div");
      item.className = `toast ${tone}`;
      item.innerHTML = `<strong>${escapeHtml(title)}</strong><div>${escapeHtml(body)}</div>`;
      stack.appendChild(item);
      setTimeout(() => item.remove(), 4500);
    }

    function playAlertTone(){
      if(!uiState.alertsEnabled){ return; }
      try{
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if(!AudioCtx){ return; }
        const ctx = new AudioCtx();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = 880;
        gain.gain.value = 0.001;
        gain.gain.exponentialRampToValueAtTime(0.08, ctx.currentTime + 0.01);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.22);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.24);
        setTimeout(() => ctx.close(), 350);
      }catch(error){}
    }

    function notifyUser(title, body, tone="info"){
      showToast(title, body, tone);
      if(!uiState.alertsEnabled){ return; }
      playAlertTone();
      try{
        if("Notification" in window && Notification.permission === "granted"){
          new Notification(title, { body });
        }
      }catch(error){}
    }

    async function toggleAlerts(){
      if(!("Notification" in window)){
        uiState.alertsEnabled = !uiState.alertsEnabled;
        saveStoredFlag("alertsEnabled", uiState.alertsEnabled);
        updateAlertControls();
        showToast("Alert", uiState.alertsEnabled ? "បានបើក alert ក្នុង app" : "បានផ្អាក alert ក្នុង app");
        return;
      }
      if(!uiState.alertsEnabled && Notification.permission === "default"){
        try{
          const permission = await Notification.requestPermission();
          if(permission === "denied"){
            showToast("Alert", "browser មិនអនុញ្ញាត notification ទេ។ app នឹងប្រើ toast ក្នុងផ្ទាំងជំនួស។", "warn");
          }
        }catch(error){}
      }
      uiState.alertsEnabled = !uiState.alertsEnabled;
      saveStoredFlag("alertsEnabled", uiState.alertsEnabled);
      updateAlertControls();
      showToast("Alert", uiState.alertsEnabled ? "បានបើកការជូនដំណឹង និងសំឡេងជូនដំណឹង" : "បានផ្អាក alert");
    }

    function updateAlertControls(){
      const button = document.getElementById("alertToggleBtn");
      const note = document.getElementById("alertStatusNote");
      const permission = "Notification" in window ? Notification.permission : "unsupported";
      button.textContent = uiState.alertsEnabled ? "ផ្អាក Alert" : "បើក Alert";
      button.classList.toggle("explorer-toggle", true);
      button.classList.toggle("active", uiState.alertsEnabled);
      if(permission === "granted"){
        note.textContent = uiState.alertsEnabled ? "Alert បើករួច: toast + browser notification + សំឡេង" : "អាចបើក alert បានគ្រប់ពេល";
      }else if(permission === "denied"){
        note.textContent = uiState.alertsEnabled ? "browser បិទ notification ដូច្នេះ app នឹងប្រើ toast និងសំឡេងក្នុងផ្ទាំង" : "browser បិទ notification; app អាចបង្ហាញ toast ប៉ុណ្ណោះ";
      }else{
        note.textContent = uiState.alertsEnabled ? "Alert បើករួច; browser អាចសួរ permission ពេលចាំបាច់" : "Alert មិនទាន់បើកទេ។";
      }
    }

    function buildSnapshotSignature(data){
      const southSpecials = (data.active_draw.traditional.south.stations || []).map(station => station.results.find(result => result.prize === "Đặc Biệt")?.numbers?.[0] || "--").join("|");
      const northSpecial = data.active_draw.traditional.north.results.find(result => result.prize === "Đặc Biệt")?.numbers?.[0] || "--";
      const kenoId = data.active_draw.vietlott?.keno?.draw_id || "";
      return [data.summary.draw_date, southSpecials, northSpecial, kenoId, data.summary.source].join("::");
    }

    function buildHitSignature(hits){
      return hits.map(hit => `${hit.watch_number}:${hit.matched_number}:${hit.station}:${hit.prize}`).join("|");
    }

    function handleDashboardAlerts(data){
      const snapshotSignature = buildSnapshotSignature(data);
      const watchSignature = buildHitSignature(data.watch_hits || []);
      if(!uiState.hasRenderedOnce){
        uiState.lastSnapshotSignature = snapshotSignature;
        uiState.lastWatchHitSignature = watchSignature;
        uiState.hasRenderedOnce = true;
        return;
      }
      if(snapshotSignature && uiState.lastSnapshotSignature && snapshotSignature !== uiState.lastSnapshotSignature){
        notifyUser(
          "មាន snapshot ថ្មី",
          `Traditional ${formatDisplayDate(data.summary.draw_date)} · ${formatSourceLabel(data.summary.source)} · Keno #${data.active_draw.vietlott?.keno?.draw_id || "N/A"}`
        );
      }
      if(watchSignature && watchSignature !== uiState.lastWatchHitSignature){
        const firstHit = data.watch_hits[0];
        notifyUser(
          "លេខតាមដានត្រូវ",
          `${data.watch_hits.length} match · ${firstHit.watch_number} ត្រូវជាមួយ ${firstHit.matched_number} នៅ ${firstHit.station}`,
          "warn"
        );
      }
      uiState.lastSnapshotSignature = snapshotSignature;
      uiState.lastWatchHitSignature = watchSignature;
    }

    function formatBroadcastClock(serverTime){
      const normalized = serverTime.replace(" ", "T");
      const dt = new Date(normalized);
      if(Number.isNaN(dt.getTime())){ return { main: "--:--:--", meridiem: "--" }; }
      let hour = dt.getHours();
      const minute = String(dt.getMinutes()).padStart(2, "0");
      const second = String(dt.getSeconds()).padStart(2, "0");
      const meridiem = hour >= 12 ? "PM" : "AM";
      hour = hour % 12 || 12;
      return { main: `${String(hour).padStart(2, "0")}:${minute}:${second}`, meridiem };
    }

    function renderBroadcastNumbers(numbers, prize){
      if(!numbers || !numbers.length){
        return '<div class="broadcast-number-stack"><div class="broadcast-num-normal">-</div></div>';
      }
      let itemClass = "broadcast-num-normal";
      if(prize === "Giải Tám" || prize === "Giải Bảy"){
        itemClass = "broadcast-num-big";
      }else if(prize === "Đặc Biệt"){
        itemClass = "broadcast-num-special";
      }else if(numbers.length >= 5){
        itemClass = "broadcast-num-small";
      }
      const stackClass = numbers.length >= 5 ? "broadcast-number-stack dense" : "broadcast-number-stack";
      return `<div class="${stackClass}">${numbers.map(number => `<div class="${itemClass}">${escapeHtml(number)}</div>`).join("")}</div>`;
    }

    function renderBroadcastStage(data){
      const southStations = data.active_draw.traditional.south.stations;
      const prizeOrder = ["Giải Tám","Giải Bảy","Giải Sáu","Giải Năm","Giải Tư","Giải Ba","Giải Nhì","Giải Nhất","Đặc Biệt"];
      const labelMap = {
        "Giải Tám": "G8",
        "Giải Bảy": "G7",
        "Giải Sáu": "G6",
        "Giải Năm": "G5",
        "Giải Tư": "G4",
        "Giải Ba": "G3",
        "Giải Nhì": "G2",
        "Giải Nhất": "G1",
        "Đặc Biệt": "DB"
      };
      const isTodayBoard = data.live_meta.has_today_results;
      const leadTag = isTodayBoard && data.live_meta.is_live_window ? "ផ្សាយ" : "ថ្មី";
      const boardRows = [];
      boardRows.push(`<div class="broadcast-cell broadcast-label"><span class="broadcast-live-tag">${leadTag}</span></div>`);
      southStations.forEach(station => {
        boardRows.push(`<div class="broadcast-cell broadcast-header">${escapeHtml(station.name)}</div>`);
      });
      prizeOrder.forEach(prize => {
        boardRows.push(`<div class="broadcast-cell broadcast-label">${escapeHtml(labelMap[prize] || prize)}</div>`);
        southStations.forEach(station => {
          const result = station.results.find(item => item.prize === prize);
          const numbers = result ? result.numbers : [];
          const cellClass = prize === "Đặc Biệt" ? "broadcast-prize-special" : "broadcast-prize";
          boardRows.push(`<div class="broadcast-cell ${cellClass}">${renderBroadcastNumbers(numbers, prize)}</div>`);
        });
      });
      document.getElementById("broadcastBoard").innerHTML = `<div class="broadcast-grid">${boardRows.join("")}</div>`;

      const prediction = data.stats.prediction;
      const summaryRows = [
        { label: "ពិសេស", left: prediction.hot_tails?.[0]?.tail || "--", right: prediction.hot_triples?.[0]?.tail || "---" },
        { label: "A", left: prediction.modeled_tails?.[0]?.tail || "--", right: prediction.modeled_triplets?.[0]?.tail || "---" },
        { label: "B", left: prediction.neighbor_tails?.[0]?.tail || "--", right: prediction.neighbor_triplets?.[0]?.tail || "---" },
        { label: "C", left: prediction.reverse_tails?.[0]?.tail || "--", right: prediction.hot_triples?.[1]?.tail || "---" },
        { label: "D", left: prediction.hot_tails?.[1]?.tail || "--", right: prediction.modeled_triplets?.[1]?.tail || "---" }
      ];
      document.getElementById("broadcastSummary").innerHTML = summaryRows.map(row => `
        <div class="summary-box">
          <div class="summary-label">${escapeHtml(row.label)}</div>
          <div class="summary-value">${escapeHtml(row.left)}</div>
          <div class="summary-value">${escapeHtml(row.right)}</div>
        </div>
      `).join("");

      const clock = formatBroadcastClock(data.live_meta.server_time);
      const currentDate = formatDisplayDate(extractDateFromTimestamp(data.live_meta.server_time));
      document.getElementById("broadcastClock").innerHTML = `<span class="clock-main">${escapeHtml(clock.main)}</span><span class="clock-meridiem">${escapeHtml(clock.meridiem)}</span>`;
      document.getElementById("broadcastDate").textContent = currentDate || formatDisplayDate(data.summary.draw_date);
      const southNames = southStations.map(item => item.name).join(" • ");
      const releaseTime = data.schedule.regions.find(item => item.key === "south")?.release_time || "16:15";
      const drawDate = formatDisplayDate(data.summary.draw_date);
      document.getElementById("broadcastKicker").textContent = isTodayBoard ? "TODAY LIVE DESK" : "LATEST CONFIRMED DRAW";
      document.getElementById("broadcastSubtitle").textContent = isTodayBoard
        ? `កំពុងតាមដានខ្សែ Miền Nam ជាមួយការអាប់ដេតស្វ័យប្រវត្តិ និងស្ថានភាពជុំបន្ទាប់`
        : `ថ្ងៃនេះ ${currentDate} · feed បច្ចុប្បន្នកំពុងផ្តល់លទ្ធផលចុងក្រោយថ្ងៃទី ${drawDate}`;
      document.getElementById("broadcastSummaryTitle").textContent = isTodayBoard ? "ប្រអប់សង្ខេប TV" : "ប្រអប់សង្ខេប TV";
      document.getElementById("broadcastSummaryCaption").textContent = isTodayBoard ? "ពិសេស និងប្រភេទ A/B/C/D" : "ពិសេស និងប្រភេទ A/B/C/D ពី snapshot ចុងក្រោយ";
      document.getElementById("broadcastNote").textContent = isTodayBoard
        ? `Miền Nam ថ្ងៃនេះ: ${southNames} · ម៉ោង ${releaseTime} ICT`
        : `ថ្ងៃបច្ចុប្បន្ន ${currentDate} · កំពុងបង្ហាញលទ្ធផលចុងក្រោយថ្ងៃទី ${drawDate} · Miền Nam: ${southNames} · ជុំបន្ទាប់ម៉ោង ${releaseTime} ICT`;

      const keno = data.active_draw.vietlott?.keno;
      if(keno){
        document.getElementById("kenoLiveSub").textContent = `ជុំ #${keno.draw_id || "N/A"} · ថ្ងៃ ${formatDisplayDate(keno.draw_date || extractDateFromTimestamp(data.live_meta.server_time))}`;
        document.getElementById("kenoLiveMeta").innerHTML = `
          <span class="keno-live-badge">Keno</span>
          <span class="keno-live-badge">ថ្ងៃនេះ ${formatDisplayDate(keno.draw_date || extractDateFromTimestamp(data.live_meta.server_time))}</span>
          <span class="keno-live-badge">20 លេខ</span>
        `;
        document.getElementById("kenoLiveBalls").innerHTML = keno.numbers.map(number => `<div class="ball">${escapeHtml(number)}</div>`).join("");
      }else{
        document.getElementById("kenoLiveSub").textContent = "មិនទាន់មានទិន្នន័យ Keno";
        document.getElementById("kenoLiveMeta").innerHTML = "";
        document.getElementById("kenoLiveBalls").innerHTML = `<div class="empty">មិនទាន់មានលេខ Keno សម្រាប់ថ្ងៃនេះទេ។</div>`;
      }
    }

    function renderWatchlist(watchlist){
      const node=document.getElementById("watchlist");
      if(!watchlist.length){node.innerHTML=`<div class="empty">មិនទាន់មានលេខតាមដានទេ។ បន្ថែមលេខមួយខាងលើ ហើយ app នឹងពិនិត្យការត្រូវពេញ ឬត្រូវចុងលេខឲ្យអ្នក។</div>`;return}
      node.innerHTML=watchlist.map(number=>`<div class="pill"><span>${escapeHtml(number)}</span><button type="button" data-number="${escapeHtml(number)}">ដកចេញ</button></div>`).join("");
      node.querySelectorAll("button[data-number]").forEach(button=>button.addEventListener("click",()=>updateWatchlist("remove",button.dataset.number)));
    }

    function renderHits(hits){
      const node=document.getElementById("hitList");
      if(!hits.length){node.innerHTML=`<div class="empty">មិនទាន់មានលេខត្រូវនៅក្នុងជុំបច្ចុប្បន្នទេ។ អ្នកអាចសាកតាមដាន tail ខ្លីៗដូចជា 68, 86, 04 ឬលេខពេញមួយ។</div>`;return}
      node.innerHTML=hits.map(hit=>`<div class="hit"><div><strong>${escapeHtml(hit.watch_number)}</strong> ត្រូវជាមួយ <strong>${escapeHtml(hit.matched_number)}</strong></div><div>${escapeHtml(hit.region)} · ${escapeHtml(hit.station)} · ${escapeHtml(hit.prize)} · ${escapeHtml(formatMatchType(hit.match_type))}</div></div>`).join("");
    }

    function renderHistory(items){
      document.getElementById("historyList").innerHTML=items.map(item=>`<div class="history-card"><div class="history-date">${escapeHtml(item.draw_date)} · ${escapeHtml(formatSourceLabel(item.source))}</div><div class="history-lines">${item.specials.map(s=>`<div>${escapeHtml(s.label)}: <strong>${escapeHtml(s.number)}</strong></div>`).join("")}</div></div>`).join("");
    }

    function renderStats(stats){
      const blocks=[`<div class="history-card"><div class="history-date">បានតាមដាន ${escapeHtml(String(stats.days_tracked))} ថ្ងៃ</div><div class="history-lines">${stats.special_tail_frequency.length?stats.special_tail_frequency.map(item=>`<div>Tail ${escapeHtml(item.tail)} ចេញ ${escapeHtml(String(item.count))} ដង</div>`).join(""):`<div>មិនទាន់មានស្ថិតិគ្រប់គ្រាន់ទេ។</div>`}</div></div>`];
      if(stats.watchlist_totals.length){blocks.push(`<div class="history-card"><div class="history-date">សរុបលេខតាមដាន</div><div class="history-lines">${stats.watchlist_totals.map(item=>`<div>${escapeHtml(item.number)}: ត្រូវ ${escapeHtml(String(item.hits))} ដង នៅក្នុង cache</div>`).join("")}</div></div>`)}
      document.getElementById("statsList").innerHTML=blocks.join("");
    }

    function renderSchedule(schedule){
      const rows = [];
      if(schedule.next_region_draw){
        rows.push(`<div class="history-card"><div class="history-date">ជុំតំបន់បន្ទាប់</div><div class="history-lines"><div>${escapeHtml(schedule.next_region_draw.label)} · ${escapeHtml(schedule.next_region_draw.time)} ICT</div><div>${escapeHtml(schedule.next_region_draw.stations.join(" • "))}</div></div></div>`);
      }
      rows.push(`<div class="history-card"><div class="history-date">Keno ជុំបន្ទាប់</div><div class="history-lines"><div>${escapeHtml(schedule.keno.next_round)}</div><div>${escapeHtml(schedule.keno.status)} · រៀងរាល់ ${escapeHtml(String(schedule.keno.interval_minutes))} នាទី</div></div></div>`);
      rows.push(`<div class="history-card"><div class="history-date">ម៉ោងប្រចាំថ្ងៃ</div><div>${schedule.regions.map(item=>`<div class="schedule-row"><div><div>${escapeHtml(item.label)}</div><div class="hint-note">${escapeHtml(item.stations.join(" • "))}</div></div><div class="schedule-meta"><div class="schedule-time">${escapeHtml(item.release_time)} ICT</div><div>${escapeHtml(formatScheduleStatus(item.status))}</div></div></div>`).join("")}<div class="schedule-row"><div><div>${escapeHtml(schedule.keno.label)}</div><div class="hint-note">${escapeHtml(schedule.keno.window)}</div></div><div class="schedule-meta"><div class="schedule-time">10 នាទី/ជុំ</div><div>${escapeHtml(schedule.keno.status)}</div></div></div></div></div>`);
      document.getElementById("scheduleList").innerHTML = rows.join("");
    }

    function renderWeeklySchedule(weeklySchedule){
      const node = document.getElementById("weeklyScheduleList");
      node.innerHTML = `
        <table class="weekly-table">
          <thead>
            <tr>
              <th>ថ្ងៃ</th>
              <th class="weekly-col-north"><span class="region-head region-north">Miền Bắc</span></th>
              <th class="weekly-col-central"><span class="region-head region-central">Miền Trung</span></th>
              <th class="weekly-col-south"><span class="region-head region-south">Miền Nam</span></th>
            </tr>
          </thead>
          <tbody>
            ${weeklySchedule.rows.map(row => `
              <tr class="${row.is_today ? "today-row" : ""}">
                <td class="weekly-day">
                  <div class="weekly-day-name">${escapeHtml(row.label)}</div>
                  <div class="weekly-day-meta">
                    ${row.is_today ? `<span class="weekly-tag">ថ្ងៃនេះ</span>` : ``}
                  </div>
                </td>
                <td class="weekly-col-north">
                  <span class="weekly-time">${escapeHtml(row.north_time)} ICT</span>
                  <div class="weekly-stations">${row.north.map(station => `<span class="weekly-station-chip">${escapeHtml(station)}</span>`).join("")}</div>
                </td>
                <td class="weekly-col-central">
                  <span class="weekly-time">${escapeHtml(row.central_time)} ICT</span>
                  <div class="weekly-stations">${row.central.map(station => `<span class="weekly-station-chip">${escapeHtml(station)}</span>`).join("")}</div>
                </td>
                <td class="weekly-col-south">
                  <span class="weekly-time">${escapeHtml(row.south_time)} ICT</span>
                  <div class="weekly-stations">${row.south.map(station => `<span class="weekly-station-chip">${escapeHtml(station)}</span>`).join("")}</div>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
    }

    function activityBadgeClass(activity){
      if(activity === "Keno") return "timeline-badge keno";
      if(activity === "Miền Nam") return "timeline-badge south";
      if(activity === "Miền Trung") return "timeline-badge central";
      if(activity === "Miền Bắc") return "timeline-badge north";
      return "timeline-badge";
    }

    function renderDailyTimeOverview(dailyTimeOverview){
      const node = document.getElementById("dailyTimeList");
      node.innerHTML = `
        <table class="timeline-table">
          <thead>
            <tr>
              <th>ម៉ោង</th>
              <th>មានអ្វីចេញ</th>
              <th>ចំណាំ</th>
            </tr>
          </thead>
          <tbody>
            ${dailyTimeOverview.rows.map(row => `
              <tr class="${row.is_current_hour ? "current-row" : ""} ${row.is_key_draw ? "key-row" : ""}">
                <td class="timeline-time">${escapeHtml(row.time)}</td>
                <td><div class="timeline-badges">${row.activities.map(activity => `<span class="${activityBadgeClass(activity)}">${escapeHtml(activity)}</span>`).join("")}</div></td>
                <td class="timeline-note">${escapeHtml(row.notes.join(" • "))}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
    }

    function renderCambodiaFocus(focus){
      const node = document.getElementById("cambodiaFocusList");
      const rows = [`<div class="history-card"><div class="history-date">${escapeHtml(focus.title)}</div><div class="history-lines"><div>${escapeHtml(focus.disclaimer)}</div></div></div>`];
      focus.items.forEach(item => {
        rows.push(`<div class="history-card"><div class="focus-row"><div class="history-date">${escapeHtml(item.name)} · ${escapeHtml(item.region)}</div><div class="focus-badges"><span class="mini-badge">${item.evidence === "historical-source" ? "មានប្រភព" : "សន្និដ្ឋាន"}</span><span class="mini-badge">${item.is_active_today ? "មានថ្ងៃនេះ" : "មិនមានថ្ងៃនេះ"}</span>${item.today_special ? `<span class="mini-badge">ĐB ${escapeHtml(item.today_special)}</span>` : ""}</div><div class="hint-note">${escapeHtml(item.reason)}</div><div class="hint-note">ម៉ោងថ្ងៃនេះ: ${escapeHtml(item.today_time)}</div></div></div>`);
      });
      node.innerHTML = rows.join("");
    }

    function renderNextRoundPick(pick){
      const sub = document.getElementById("nextRoundPickSub");
      const row = document.getElementById("nextRoundPickRow");
      const note = document.getElementById("nextRoundPickDisclaimer");
      if(!pick || !pick.available){
        sub.textContent = "មិនទាន់មានជុំបន្ទាប់សម្រាប់ថ្ងៃនេះទេ។";
        row.innerHTML = `<div class="empty">សូមរង់ចាំជុំបន្ទាប់ ឬ refresh ទិន្នន័យ។</div>`;
        note.textContent = "";
        return;
      }
      const stationsText = pick.stations && pick.stations.length ? pick.stations.join(" • ") : "";
      sub.textContent = `${pick.round_label} · ម៉ោង ${pick.round_time}${pick.minutes_until!=null ? ` · នៅសល់ប្រមាណ ${pick.minutes_until} នាទី` : ""}`;
      row.innerHTML = `
        <div class="pick-badge"><div class="pick-badge-label">2 ខ្ទង់</div><div class="pick-badge-value">${escapeHtml(pick.tail || "--")}</div></div>
        <div class="pick-badge"><div class="pick-badge-label">3 ខ្ទង់</div><div class="pick-badge-value">${escapeHtml(pick.triple || "---")}</div></div>
        <div class="pick-meta">
          <div><strong>${escapeHtml(pick.round_label)}</strong>${stationsText ? ` · ${escapeHtml(stationsText)}` : ""}</div>
          <div>${escapeHtml(pick.tail_reason || "")}</div>
          <div>${escapeHtml(pick.triple_reason || "")}</div>
        </div>
      `;
      note.textContent = pick.disclaimer || "";
    }

    function renderPredictions(prediction){
      const node=document.getElementById("predictionList");
      const sections=[`<div class="history-card"><div class="history-date">សម្គាល់សំខាន់</div><div class="history-lines"><div>${escapeHtml(prediction.disclaimer)}</div></div></div>`];

      const buildRows=(title,items)=>`<div class="history-card"><div class="history-date">${escapeHtml(title)}</div><div class="history-lines">${items.length?items.map(item=>`<div><span class="hint-tail">${escapeHtml(item.tail)}</span><span class="hint-note">${escapeHtml(item.reason)}</span></div>`).join(""):`<div>មិនទាន់មានតម្រុយគ្រប់គ្រាន់ទេ។</div>`}</div></div>`;

      sections.push(buildRows("Tail ក្តៅ",prediction.hot_tails||[]));
      sections.push(buildRows("Tail ដែលម៉ូដែលជ្រើស",prediction.modeled_tails||[]));
      sections.push(buildRows("លេខ 3 ខ្ទង់ក្តៅ",prediction.hot_triples||[]));
      sections.push(buildRows("លេខ 3 ខ្ទង់ដែលម៉ូដែលជ្រើស",prediction.modeled_triplets||[]));
      sections.push(buildRows("Tail បញ្ច្រាស",prediction.reverse_tails||[]));
      sections.push(buildRows("Tail ជិតខាង",prediction.neighbor_tails||[]));
      sections.push(buildRows("លេខ 3 ខ្ទង់ជិតខាង",prediction.neighbor_triplets||[]));
      node.innerHTML=sections.join("");
    }

    function renderPosts(posts){
      document.getElementById("postList").innerHTML = posts.map(post => `<div class="history-card"><div class="post-tag">${escapeHtml(post.tag)}</div><div class="history-date">${escapeHtml(post.title)}</div><div class="post-body">${escapeHtml(post.body)}</div></div>`).join("");
    }

    function matchesExplorer(regionKey, stationName, numbers=[]){
      if(uiState.regionFilter !== "all" && uiState.regionFilter !== regionKey){ return false; }
      const favorite = isFavoriteStation(stationName);
      if(uiState.favoritesOnly && !favorite){ return false; }
      const query = uiState.searchQuery.trim().toLowerCase();
      if(!query){ return true; }
      const haystack = [stationName, ...numbers].join(" ").toLowerCase();
      return haystack.includes(query);
    }

    function sortByFavorite(items, getName, fallbackCompare){
      return [...items].sort((left, right) => {
        const leftFav = isFavoriteStation(getName(left)) ? 1 : 0;
        const rightFav = isFavoriteStation(getName(right)) ? 1 : 0;
        if(leftFav !== rightFav){ return rightFav - leftFav; }
        return fallbackCompare(left, right);
      });
    }

    function renderFavoriteStationPills(items){
      const node = document.getElementById("favoriteStationPills");
      const available = new Map(items.map(item => [normalizeStationKey(item.station), item.station]));
      const favorites = uiState.favoriteStations.filter(name => available.has(normalizeStationKey(name)));
      if(!favorites.length){
        node.innerHTML = `<div class="empty">មិនទាន់មានស្ថានីពេញចិត្តទេ។ ចូលទៅផ្ទាំង "លម្អិត" ហើយចុចផ្កាយលើ station card ណាមួយដើម្បី pin វា។</div>`;
        return;
      }
      node.innerHTML = favorites.map(name => {
        const station = available.get(normalizeStationKey(name)) || name;
        return `<div class="pill"><span>${escapeHtml(station)}</span><button type="button" data-remove-favorite="${escapeHtml(station)}">ដកចេញ</button></div>`;
      }).join("");
      node.querySelectorAll("button[data-remove-favorite]").forEach(button => button.addEventListener("click", () => toggleFavoriteStation(button.dataset.removeFavorite)));
    }

    function updateFilterSummary(items, shownCount){
      const favorites = items.filter(item => isFavoriteStation(item.station)).length;
      const parts = [`បង្ហាញ ${shownCount}/${items.length} ស្ថានី`];
      if(uiState.regionFilter !== "all"){
        parts.push(`តំបន់ ${uiState.regionFilter === "south" ? "Miền Nam" : uiState.regionFilter === "central" ? "Miền Trung" : "Miền Bắc"}`);
      }
      if(uiState.searchQuery){
        parts.push(`ស្វែងរក "${uiState.searchQuery}"`);
      }
      if(uiState.favoritesOnly){
        parts.push("តែស្ថានីពេញចិត្ត");
      }
      parts.push(`pin រួច ${favorites} ស្ថានី`);
      document.getElementById("filterSummary").textContent = parts.join(" · ");
      const favoriteOnlyBtn = document.getElementById("favoriteOnlyBtn");
      favoriteOnlyBtn.classList.toggle("active", uiState.favoritesOnly);
    }

    function renderStationSummary(items){
      const filtered = sortByFavorite(
        items.filter(item => matchesExplorer(item.region_key || "south", item.station, [item.special, item.first_prize])),
        item => item.station,
        (left, right) => `${left.time}-${left.station}`.localeCompare(`${right.time}-${right.station}`)
      );
      renderFavoriteStationPills(items);
      updateFilterSummary(items, filtered.length);
      document.getElementById("stationSummaryList").innerHTML = filtered.length ? filtered.map(item => `
        <div class="summary-card">
          <div class="summary-top">
            <div>
              <div class="summary-station">${escapeHtml(item.station)}</div>
              <div class="hint-note">${escapeHtml(item.region)} · ${escapeHtml(item.time)} ICT</div>
            </div>
            <div class="summary-actions">
              <button type="button" class="station-favorite ${isFavoriteStation(item.station) ? "is-active" : ""}" data-favorite-station="${escapeHtml(item.station)}" aria-label="favorite ${escapeHtml(item.station)}">★</button>
              <div class="focus-badges">
              ${item.popular_in_cambodia ? '<span class="mini-badge">ខ្មែរតាមច្រើន</span>' : ''}
              <span class="mini-badge">${escapeHtml(String(item.results_count))} លេខ</span>
              </div>
            </div>
          </div>
          <div class="summary-stats">
            <div class="summary-stat">
              <span>លេខពិសេស</span>
              <strong class="summary-number">${escapeHtml(item.special)}</strong>
            </div>
            <div class="summary-stat">
              <span>លេខទី 1</span>
              <strong class="summary-number">${escapeHtml(item.first_prize)}</strong>
            </div>
          </div>
          <div class="history-lines" style="margin-top:12px">
            <div>ម៉ោងចេញ: ${escapeHtml(item.time)} ICT</div>
            <div>តំបន់: ${escapeHtml(item.region)}</div>
          </div>
        </div>
      `).join("") : `<div class="station-empty">មិនមានស្ថានីត្រូវនឹង search/filter បច្ចុប្បន្នទេ។ សាកសម្អាត filter ឬប្តូរតំបន់ម្ដងទៀត។</div>`;
      bindFavoriteButtons();
    }

    function renderPrizeCard(result){
      const isHighlight = result.prize === "Đặc Biệt" || result.prize === "Giải Nhất";
      return `
        <div class="prize-card ${isHighlight ? "highlight" : ""}">
          <div class="prize-head">
            <div class="prize-label">${escapeHtml(result.prize)}</div>
            <div class="prize-count">${escapeHtml(String(result.numbers.length))} លេខ</div>
          </div>
          <div class="prize-values">
            ${result.numbers.map(number => `<span class="prize-ball">${escapeHtml(number)}</span>`).join("")}
          </div>
        </div>
      `;
    }

    function renderStation(station, regionKey){
      const special = station.results.find(result => result.prize === "Đặc Biệt")?.numbers?.[0] || "--";
      return `
        <div class="station">
          <div class="station-top">
            <div class="station-name">${escapeHtml(station.name)}</div>
            <div class="station-actions">
              <button type="button" class="station-favorite ${isFavoriteStation(station.name) ? "is-active" : ""}" data-favorite-station="${escapeHtml(station.name)}" aria-label="favorite ${escapeHtml(station.name)}">★</button>
              <span class="station-chip">${escapeHtml(regionKey === "north" ? "MB" : "ĐB")} ${escapeHtml(special)}</span>
            </div>
          </div>
          <div class="prize-grid">
            ${station.results.map(renderPrizeCard).join("")}
          </div>
        </div>
      `;
    }

    function renderBoards(draw){
      const north=draw.traditional.north;
      const boards=[];
      const northStation = { name: "Miền Bắc", results: north.results };
      if(matchesExplorer("north", northStation.name, north.results.flatMap(result => result.numbers))){
        boards.push(`<section class="board"><div class="board-head"><h3>${escapeHtml(north.label)}</h3><div class="board-meta">${north.special_codes.length?escapeHtml(north.special_codes.join(" · ")):"មិនមានលេខកូដ"}</div></div><div class="station-grid">${renderStation(northStation, "north")}</div></section>`);
      }
      ["south","central"].forEach(key=>{
        const region=draw.traditional[key];
        const filteredStations = sortByFavorite(
          region.stations.filter(station => matchesExplorer(key, station.name, station.results.flatMap(result => result.numbers))),
          station => station.name,
          (left, right) => left.name.localeCompare(right.name)
        );
        if(!filteredStations.length){ return; }
        boards.push(`<section class="board"><div class="board-head"><h3>${escapeHtml(region.label)}</h3><div class="board-meta">${escapeHtml(filteredStations.length+" ខេត្ត/ស្ថានីយ")}</div></div><div class="station-grid">${filteredStations.map(station => renderStation(station, key)).join("")}</div></section>`);
      });
      document.getElementById("boards").innerHTML = boards.length ? boards.join("") : `<div class="station-empty">មិនមាន station card ត្រូវនឹង search/filter បច្ចុប្បន្នទេ។</div>`;
      bindFavoriteButtons();
    }

    function toggleFavoriteStation(name){
      const normalized = normalizeStationKey(name);
      const exists = uiState.favoriteStations.some(item => normalizeStationKey(item) === normalized);
      if(exists){
        uiState.favoriteStations = uiState.favoriteStations.filter(item => normalizeStationKey(item) !== normalized);
      }else{
        uiState.favoriteStations = [...uiState.favoriteStations, name].sort((left, right) => left.localeCompare(right));
      }
      saveStoredList("favoriteStations", uiState.favoriteStations);
      renderFilteredSections();
    }

    function bindFavoriteButtons(){
      document.querySelectorAll("button[data-favorite-station]").forEach(button => {
        if(button.dataset.favoriteBound === "true"){ return; }
        button.dataset.favoriteBound = "true";
        button.addEventListener("click", () => toggleFavoriteStation(button.dataset.favoriteStation));
      });
    }

    function renderFilteredSections(){
      if(!uiState.dashboardData){ return; }
      renderBoards(uiState.dashboardData.active_draw);
      renderStationSummary(uiState.dashboardData.station_time_summary);
    }

    function syncExplorerControls(){
      document.getElementById("stationSearchInput").value = uiState.searchQuery;
      document.getElementById("regionFilterSelect").value = uiState.regionFilter;
      document.getElementById("favoriteOnlyBtn").classList.toggle("active", uiState.favoritesOnly);
      updateAlertControls();
    }

    function applyExplorerControls(){
      uiState.searchQuery = document.getElementById("stationSearchInput").value.trim();
      uiState.regionFilter = document.getElementById("regionFilterSelect").value;
      renderFilteredSections();
    }

    function clearExplorerControls(){
      uiState.searchQuery = "";
      uiState.regionFilter = "all";
      uiState.favoritesOnly = false;
      syncExplorerControls();
      renderFilteredSections();
    }

    function renderKeno(draw){
      const keno=draw.vietlott.keno;
      const node=document.getElementById("kenoSection");
      if(!keno){node.innerHTML=`<div class="empty">មិនទាន់ parse បានផ្នែក Keno ពី feed បច្ចុប្បន្នទេ។</div>`;return}
      node.innerHTML=`<div class="history-card"><div class="history-date">ជុំ #${escapeHtml(keno.draw_id||"N/A")} · ${escapeHtml(keno.draw_date||draw.draw_date)}</div><div class="keno">${keno.numbers.map(number=>`<div class="ball">${escapeHtml(number)}</div>`).join("")}</div></div>`;
    }

    function renderDashboard(data){
      uiState.dashboardData = data;
      renderBroadcastStage(data);renderMetrics(data.summary);renderControlMeta(data.summary);renderLiveMeta(data.live_meta);renderAccuracy(data.accuracy);renderNextRoundPick(data.next_round_pick);renderWatchlist(data.watchlist);renderHits(data.watch_hits);renderHistory(data.history);renderCambodiaFocus(data.cambodia_focus);renderSchedule(data.schedule);renderWeeklySchedule(data.weekly_schedule);renderDailyTimeOverview(data.daily_time_overview);renderPredictions(data.stats.prediction);renderStats(data.stats);renderPosts(data.posts);renderFilteredSections();renderKeno(data.active_draw);syncExplorerControls();handleDashboardAlerts(data);
      document.body.classList.add("dashboard-ready");
      startLiveTimers(data.live_meta.auto_refresh_seconds);
      setStatus(`បានផ្ទុកទិន្នន័យ ${formatSourceLabel(data.summary.source)} សម្រាប់ថ្ងៃ ${data.summary.draw_date}`);
      setError(data.last_fetch_error?`ព្រមានពេលទាញទិន្នន័យថ្មី: ${data.last_fetch_error}`:"");
    }

    async function loadDashboard(){
      try{
        setStatus("កំពុងផ្ទុកផ្ទាំង...");
        renderDashboard(await requestJsonWithRetry("/api/dashboard",{},{
          attempts: 5,
          delayMs: 3000,
          onRetry: (attempt) => setStatus(`កំពុងរង់ចាំ Render ភ្ញាក់... សាកល្បងម្ដងទៀត (${attempt + 1}/5)`, true)
        }));
      }catch(error){
        setStatus("មិនអាចផ្ទុកផ្ទាំងបានទេ",true);
        setError(`${error.message} · បើជា Render Free សូមរង់ចាំ 20-60 វិនាទី រួច refresh ម្តងទៀត`);
      }
    }

    async function refreshDashboard(isAuto=false){
      try{
        setStatus(isAuto ? "កំពុង update live ផ្ទាល់..." : "កំពុងទាញទិន្នន័យថ្មី...");
        renderDashboard(await requestJson("/api/refresh",{method:"POST",body:"{}"}));
      }catch(error){
        setStatus("ការទាញទិន្នន័យថ្មីបរាជ័យ",true);
        setError(error.message);
      }
    }

    async function updateWatchlist(action,number){
      try{
        renderDashboard(await requestJson("/api/watchlist",{method:"POST",body:JSON.stringify({action,number})}));
      }catch(error){
        setError(error.message);
      }
    }

    document.getElementById("refreshBtn").addEventListener("click",refreshDashboard);
    document.getElementById("toggleLiveBtn").addEventListener("click",()=>{
      liveState.enabled = !liveState.enabled;
      updateToggleLiveButton();
      if(liveState.enabled){
        loadDashboard();
      }else{
        clearLiveTimers();
        const label = document.getElementById("liveCountdownLabel");
        if(label){ label.textContent = "auto refresh ផ្អាក"; }
      }
    });
    document.querySelectorAll(".tab-btn[data-view]").forEach(button=>{
      button.addEventListener("click",()=>{
        document.body.dataset.view = button.dataset.view;
        updateViewTabs();
      });
    });
    document.getElementById("reloadBtn").addEventListener("click",loadDashboard);
    document.getElementById("stationSearchInput").addEventListener("input",applyExplorerControls);
    document.getElementById("regionFilterSelect").addEventListener("change",applyExplorerControls);
    document.getElementById("favoriteOnlyBtn").addEventListener("click",()=>{
      uiState.favoritesOnly = !uiState.favoritesOnly;
      syncExplorerControls();
      renderFilteredSections();
    });
    document.getElementById("alertToggleBtn").addEventListener("click",toggleAlerts);
    document.getElementById("clearExplorerBtn").addEventListener("click",clearExplorerControls);
    document.getElementById("watchForm").addEventListener("submit",async event=>{event.preventDefault();const input=document.getElementById("watchInput");const number=input.value.trim();if(!number)return;await updateWatchlist("add",number);input.value="";input.focus()});
    loadDashboard();
  </script>
</body>
</html>
"""


class LotteryRequestHandler(BaseHTTPRequestHandler):
    server_version = "LotteryTracker/1.0"

    @property
    def app(self) -> LotteryTrackerApp:
        return self.server.app  # type: ignore[attr-defined]

    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, body: str) -> None:
        encoded = body.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(encoded)

    def _read_json_body(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length) if content_length else b"{}"
        if not raw_body:
            return {}
        return json.loads(raw_body.decode("utf-8"))

    def do_GET(self) -> None:
        if self.path == "/":
            self._send_html(INDEX_HTML)
            return
        if self.path == "/api/dashboard":
            self._send_json(self.app.build_dashboard())
            return
        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path == "/api/refresh":
            self.app.refresh_data()
            self._send_json(self.app.build_dashboard())
            return

        if self.path == "/api/watchlist":
            try:
                payload = self._read_json_body()
                action = payload.get("action")
                number = str(payload.get("number", ""))
                if action == "add":
                    self.app.add_watch_number(number)
                elif action == "remove":
                    self.app.remove_watch_number(number)
                else:
                    raise ValueError("Unknown watchlist action")
            except (json.JSONDecodeError, ValueError) as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            self._send_json(self.app.build_dashboard())
            return

        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def log_message(self, format: str, *args: Any) -> None:
        return


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Vietnam Lottery Tracker web app.")
    parser.add_argument(
        "--host",
        default=os.environ.get("HOST", "0.0.0.0"),
        help="Host to bind the web server.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8000")),
        help="Port to bind the web server.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser tab.",
    )
    parser.add_argument(
        "--dump-json",
        action="store_true",
        help="Print the dashboard payload as JSON and exit.",
    )
    parser.add_argument(
        "--skip-refresh",
        action="store_true",
        help="Do not try a live refresh on startup.",
    )
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    app = LotteryTrackerApp(STATE_PATH)
    if not args.skip_refresh:
        app.refresh_data()

    if args.dump_json:
        print(json.dumps(app.build_dashboard(), ensure_ascii=False, indent=2))
        return 0

    server = ThreadingHTTPServer((args.host, args.port), LotteryRequestHandler)
    server.app = app  # type: ignore[attr-defined]
    url = f"http://{args.host}:{args.port}"

    print(f"{APP_TITLE} is running at {url}")
    print(f"State file: {STATE_PATH}")
    print("Press Ctrl+C to stop.")

    if not args.no_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\\nServer stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
