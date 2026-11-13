"""IBM Plex Sans KR(스타유니브와 같은 글꼴) 세 굵기를 사이트에 나오는 글자만 남긴 서브셋(docs/fonts)으로 만든다.

자체 호스팅은 font-display를 직접 정하기 위해서다(CDN 다이나믹 서브셋은 고정돼 있다).
docs/*.html을 읽으므로 generate_pages.py 다음에 돌린다.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
from fontTools.ttLib import TTFont

FONT_DOWNLOAD_RETRIES = 3
FONT_DOWNLOAD_BACKOFF_SEC = 3
# CDN이 에러 페이지를 200으로 돌려주는 경우를 거른다.
WOFF2_MAGIC = b"wOF2"

ROOT = Path(__file__).resolve().parent.parent
FONT_BASE = "https://cdn.jsdelivr.net/npm/@ibm/plex-sans-kr@1.1.0/fonts/complete/woff2/hinted"
FONT_FILES = ("IBMPlexSansKR-Regular.woff2", "IBMPlexSansKR-SemiBold.woff2", "IBMPlexSansKR-Bold.woff2")
OUTPUT_DIR = ROOT / "docs" / "fonts"
DOCS_DIR = ROOT / "docs"

MEMBER_TEXT_FIELDS = ("nickname", "affiliation", "tier", "role")
# 선수 검색 명단(휴면 선수 포함)에서 화면에 나오는 칸
SEARCH_TEXT_FIELDS = ("nickname", "elo_name", "affiliation")

# 스캔에서 놓쳐도 항상 넣는 안전판.
BASE_CHARS = (
    " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
    "abcdefghijklmnopqrstuvwxyz{|}~"
    "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎㄲㄸㅃㅆㅉㅏㅑㅓㅕㅗㅛㅜㅠㅡㅣㅐㅔㅘㅙㅚㅝㅞㅟㅢ"
    "테란저그프로토스랜덤"  # 프로필의 종족 칸(DB가 이 네 이름으로 맞춘다)
)


def _rpc(name: str):
    """공개 읽기 함수 응답(JSON). 조회 실패는 예외로 올려 생성을 멈춘다."""
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY") or ""
    if not url or not key:
        raise RuntimeError("SUPABASE_URL·SUPABASE_PUBLISHABLE_KEY가 없습니다")
    resp = requests.get(f"{url}/rest/v1/rpc/{name}", headers={"apikey": key}, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _fetch_member_rows() -> list:
    """화면에 나오는 선수 목록(api_daily_stats)과 선수 검색 명단(elo_players_list, {"c": 열, "r": 행})."""
    rows = _rpc("api_daily_stats")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("선수 목록 응답 형식이 올바르지 않습니다")
    search = _rpc("elo_players_list")
    if not isinstance(search, dict) or not isinstance(search.get("c"), list) or not isinstance(search.get("r"), list):
        raise ValueError("선수 검색 명단 응답 형식이 올바르지 않습니다")  # noqa: TRY004 - 위 검사와 같은 응답 형식 오류
    rows += [dict(zip(search["c"], values)) for values in search["r"]]
    return rows


def collect_used_characters() -> set:
    chars = set(BASE_CHARS)
    # 지난 날짜에는 은퇴 멤버도 나오므로 기존 글리프는 명단에서 빠져도 남긴다.
    previous_path = OUTPUT_DIR / FONT_FILES[0]
    if previous_path.exists():
        with TTFont(previous_path) as previous:
            chars.update(chr(code) for code in previous.getBestCmap())

    for row in _fetch_member_rows():
        for field in (*MEMBER_TEXT_FIELDS, *SEARCH_TEXT_FIELDS):
            if row.get(field):
                chars.update(str(row[field]))

    # app.js가 그려 넣는 문구도 화면 글자다
    if DOCS_DIR.exists():
        # *.min.js는 외부 라이브러리라 화면 글자가 아니다
        js = [p for p in DOCS_DIR.glob("*.js") if not p.name.endswith(".min.js")]
        for p in [*DOCS_DIR.glob("*.html"), *js]:
            chars.update(p.read_text(encoding="utf-8"))

    chars = {c for c in chars if c == " " or c.isprintable()}
    return chars


def _download_font(name: str):
    """폰트 원본 bytes, 실패하면 None. 실패하면 지난 글꼴로 배포되므로(워크플로는 경고만) 재시도한다."""
    for attempt in range(1, FONT_DOWNLOAD_RETRIES + 1):
        try:
            resp = requests.get(f"{FONT_BASE}/{name}", timeout=60)
            resp.raise_for_status()
            content = resp.content
            if not content.startswith(WOFF2_MAGIC):
                raise ValueError(f"woff2 형식이 아닙니다(앞 4바이트={content[:4]!r})")
            return content
        except (requests.RequestException, ValueError) as e:
            print(f"[경고] 폰트 원본 다운로드 실패 ({attempt}/{FONT_DOWNLOAD_RETRIES}): {e}", file=sys.stderr)
            if attempt < FONT_DOWNLOAD_RETRIES:
                time.sleep(FONT_DOWNLOAD_BACKOFF_SEC * attempt)
    print("[오류] 폰트 원본을 받지 못했습니다 - 기존 폰트 파일을 그대로 둡니다.", file=sys.stderr)
    return None


def _subset(name: str, unicodes_file: Path, tmpdir: Path) -> Path:
    """굵기 하나를 받아 줄인 임시 파일. 실패하면 멈춘다(기존 글꼴은 그대로)."""
    content = _download_font(name)
    if content is None:
        sys.exit(1)
    full = tmpdir / f"full-{name}"
    full.write_bytes(content)
    out = tmpdir / name
    cmd = [
        sys.executable,
        "-m",
        "fontTools.subset",
        str(full),
        f"--unicodes-file={unicodes_file}",
        f"--output-file={out}",
        "--flavor=woff2",
    ]
    # 멈추면 워크플로 시간 제한(20분)까지 매달리지 않게 한다.
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
    except subprocess.TimeoutExpired:
        print(f"[오류] {name} 서브셋 작업이 300초를 넘겨 중단했습니다.", file=sys.stderr)
        sys.exit(1)
    if result.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        print(f"[오류] {name} 서브셋 실패:\n{result.stderr}", file=sys.stderr)
        sys.exit(1)
    return out


def main():
    try:
        chars = collect_used_characters()
    except Exception as e:  # noqa: BLE001 - 어떤 실패든 기존 글꼴을 보존하고 멈춘다
        print(f"[오류] 사용 문자 수집 실패 - 기존 폰트를 보존합니다: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[준비] 실제 사용 문자 {len(chars)}개 확인")

    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        # 문자가 수천 개면 --unicodes= 인자가 ARG_MAX에 가까워져 파일로 넘긴다.
        unicodes_file = tmpdir / "unicodes.txt"
        unicodes_file.write_text("\n".join(f"U+{ord(c):04X}" for c in sorted(chars)), encoding="utf-8")
        # 세 굵기가 모두 된 뒤에 옮긴다(굵기마다 글자가 다른 상태로 배포되지 않게).
        made = [_subset(name, unicodes_file, tmpdir) for name in FONT_FILES]
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        for path in made:
            dst = OUTPUT_DIR / path.name
            shutil.move(str(path), str(dst))
            print(f"[완료] {dst} 생성됨 ({dst.stat().st_size / 1024:.1f}KB)")


if __name__ == "__main__":
    main()
