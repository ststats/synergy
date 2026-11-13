# Synergy

스타 방송 통계를 보여주는 정적 웹사이트 저장소입니다. 통계와 날짜 목록은 공유 Supabase의 공개 읽기 함수로 받으며, 수집과 계산은 `ststat`가 담당합니다.

## 웹 빌드

```powershell
python -m pip install -r requirements.txt
python scripts/generate_pages.py
python scripts/write_supabase_browser_config.py
python -m pip install -r requirements-dev.txt
python -m pytest -q                   # tests/ (escape·페이지 렌더·티어 순서·공개 키만 쓰는지)
```

- 페이지 원본은 `templates/`(스타유니브와 같은 자리)이고, 빌드 결과 `docs/`는 저장소에 없습니다.
- 배포 때 `scripts/build_tools/minify_assets.mjs`가 `docs/`의 JS·CSS·HTML에서 주석과 공백을 뺍니다(변수 이름·코드는 그대로, 원본과 구문 트리가 같을 때만). 원본의 주석은 그대로 두면 됩니다. 로컬에서 확인: `npm ci && npm run minify`.
- `scripts/build_tools/`는 스타유니브의 같은 경로에서 생성한 배포본입니다. 직접 수정하지 않고 스타유니브에서 `python scripts/sync_build_tools.py ../synergy`로 갱신합니다. `.github/build-tools.json`에 파일 해시를 고정하며 CI에서 검사합니다. 빌드에는 다른 로컬 저장소가 필요하지 않습니다.
- main push 검사는 Build에서 한 번 실행합니다. `.github/build-paths.json`에 해당하는 변경만 배포하며, 문서·테스트만 바뀐 push도 검사는 수행합니다. 수동 실행은 검사 후 항상 빌드합니다.
- 색·글꼴·둥글기는 스타유니브와 같은 디자인을 씁니다(`templates/style.css` 맨 위 토큰, 글꼴 IBM Plex Sans KR). 밝은·어두운 모드는 `templates/theme.js`가 `<head>`에서 먼저 정합니다.
- 페이지 동작은 `templates/app.js`에 있고(빌드가 `docs/app.js`로 복사), 페이지마다 다른 값은 HTML의 `<script type="application/json" id="page-config">`로 넘깁니다. CSP로 인라인 스크립트를 막으므로 `onclick="…"`·`onerror="…"`나 실행되는 인라인 `<script>`는 쓰지 않습니다(이미지 대체는 `data-fallback="hidden|none"`). 테스트는 페이지와 `app.js`에 `on*` 속성·인라인 스크립트가 없는지 확인합니다.
- 티어 순서(`templates/app.js`의 `TIER_ORDER`)는 스타유니브 `core.js`의 `SITE_ORDER.tiers`, ststat `processors/staruniv_ranking.py`와 같아야 합니다. 테스트는 `app.js`의 값이 테스트 파일 안 사본과 같은지만 확인하므로 바꿀 때 함께 고칩니다.

페이지의 데이터는 공유 Supabase의 **공개 읽기 함수**만 부릅니다(표는 직접 읽지 않고, 브라우저(anon)에는 표 권한이 없음). 테스트는 `app.js`가 아래 표의 함수만 부르는지 확인합니다.
함수는 화면에 나오는 칸·행만 돌려줍니다. 빌드도 서비스 키 없이 공개 키만 씁니다(글꼴에 넣을 선수 이름 글자는 `api_daily_stats`·`elo_players_list`로 받음).

| 화면 | 함수 |
|---|---|
| 대학 카드 목록(날짜별·최신, 지난달 순위 계산용 가벼운 조회) | `api_daily_stats` |
| 날짜 목록 | `api_stats_dates` |
| 방송 중 점 | `api_live_ids` |
| 대학 로고(현황판 색이 없을 때의 카드 색) | `api_university_logos` |
| 대학 카드 색(현황판 색) | `api_team_order` |
| 선수 검색(휴면 선수 포함) | `elo_players_list` |
| 개인 페이지(휴면 선수 포함, 생년월일 등 프로필 칸) | `player_profile_stats`, `player_live` |

GitHub Actions는 수동 실행과 관련 소스 변경으로 웹을 다시 빌드하고, 결과(`docs/`)를 저장소에 커밋하지 않고 GitHub Pages로 바로 배포합니다(Settings → Pages → Source: GitHub Actions). Vercel 주소는 빌드하지 않고 `docs/vercel.json`이 모든 주소를 GitHub Pages로 넘깁니다(Vercel 프로젝트의 Root Directory = `docs`, 스타유니브와 같음). 운영 주기 실행은 Supabase pg_cron(staruniv `supabase/schedule.sql`의 `synergy-build`)이 매일 00:05(한국 시간)에 `workflow_dispatch`를 호출합니다. 빌드는 먼저 테스트(`test.yml`)를 돌리고, 실패하면 배포하지 않습니다. 필요한 설정은 변수 `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`입니다. 변수 `SITE_URL`(선택)은 검색엔진용 사이트 정보(JSON-LD)에 넣는 주소이며, 없으면 `https://ststats.github.io/synergy`를 씁니다.

공유 DB 스키마, 공개 읽기 함수와 거르는 조건(휴면 제외 등)은 `ststat/supabase/ststat.sql`에서 관리합니다(`player_profile_stats`는 9번, `player_live`는 12번, 나머지는 14번).
화면에 새 칸이 필요하면 그 함수를 먼저 고친 뒤 `templates/app.js`를 바꿉니다.

## 대학 로고

- 로고는 **스타유니브 어드민 → 전적 → 팀 관리**에서 올립니다(자동으로 96px로 줄이고 로고 색도 뽑음. 카드 색은 현황판 색이 먼저).
  페이지가 열릴 때 공개 읽기 함수(`api_university_logos`)로 받으므로 다시 빌드할 필요가 없습니다.
- 로고가 없는 대학(신생 등)은 이미지를 요청하지 않고 대학 색 바탕에 이름 첫 글자를 보여 줍니다.
- `assets/logos/`에는 사이트 아이콘(파비콘·숲 로고) 원본만 둡니다(빌드가 줄여 `docs/logos/`에 싣음).
