# threads-auto

스레드(Threads) **예약 발행** 저장소. [seongji-code/trace-threads](https://github.com/seongji-code/trace-threads) 를 바탕으로
`@ant_onio_k` 운영에 맞게 정리하고, **60일 토큰 자동 갱신**을 더했습니다.

- 글 파일과 이미지를 폴더에 넣고 `schedule.txt` 에 한 줄 적는 것이 곧 예약입니다.
- GitHub Actions 가 **30분마다** 깨어나 시각이 지난 줄을 스레드에 올립니다. cron-job.org 같은 외부 서비스 없이 돕니다.
- 올라간 줄은 `schedule.txt` 에서 사라지고 본문·이미지는 `done/` 으로 옮겨집니다. 그래서 같은 글이 두 번 올라가지 않습니다.
- 실패한 줄은 그대로 남아 다음 회차(30분 뒤)에 다시 시도합니다.

```
threads-auto/
├─ schedule.txt              예약표 (탭 구분)
├─ posts/                    올릴 본문 .txt
├─ images/                   올릴 이미지 (public 저장소라 예약 시점에 공개됨)
├─ done/                     발행 끝난 본문·이미지가 자동으로 쌓이는 곳
├─ accounts/ant_onio_k/
│   └─ reply.txt             기본 첫 댓글(공정위 고지 + 인포크링크)
├─ run.py                    예약 확인 → 발행 스크립트 (원본과 호환)
├─ scripts/refresh_tokens.py 60일 토큰 갱신 스크립트
└─ .github/workflows/
    ├─ post.yml              30분마다 발행
    └─ refresh-token.yml     매월 1·15일 토큰 갱신
```

---

## 1. 글 한 편 예약하는 순서

1. 이미지를 `images/` 에 넣는다 (없어도 됨) — 파일명은 **영문·숫자·하이픈**만
2. 본문을 `posts/` 에 `.txt` 로 저장한다 (예: `posts/1201_lunch.txt`)
3. `schedule.txt` 에 한 줄 추가 — **칸 사이는 탭(Tab)**, 스페이스 아님
4. 커밋 · 푸시

그 시각이 지난 다음 30분 회차에 올라갑니다. (푸시한 뒤 최대 30~60분 뒤)

## 2. `schedule.txt` 쓰는 법

```
2026-12-01T12:15:00+09:00	ant_onio_k	posts/1201_lunch.txt	card-1201.png
2026-12-02T08:30:00+09:00	ant_onio_k	posts/1202_am.txt	-
2026-12-03T20:30:00+09:00	ant_onio_k	posts/1203_pm.txt	a.png,b.png,c.png
```

| 칸 | 내용 |
|---|---|
| 1 시각 | ISO 8601. 한국 시간이면 뒤에 `+09:00` 을 붙인다. 이 시각이 지나면 발행 |
| 2 계정 | `accounts/` 아래 폴더 이름 = `ant_onio_k` |
| 3 본문파일 | 저장소 안 경로 (`posts/....txt`) |
| 4 이미지 | `images/` 안의 파일명. 여러 장은 쉼표로. 없으면 `-` |

`#` 로 시작하는 줄과 빈 줄은 무시됩니다. 지난 회차에 실패한 줄은 손대지 않아도 자동으로 재시도합니다.

> **시각은 "언제부터 올릴 수 있는가"입니다.** GitHub 의 schedule 은 트래픽이 몰리면 몇 분에서
> 수십 분(길면 1시간 이상) 늦게 깨어날 수 있습니다. 12:15 로 적으면 12:15~13:15 사이에 올라간다는
> 뜻으로 잡으세요. 분 단위로 정확해야 하는 날은 아래 4번의 **수동 실행**을 그 시각에 눌러 주면 됩니다.

## 3. 본문과 첫 댓글

본문 파일은 그대로 글이 됩니다. **링크는 본문에 넣지 않고 첫 댓글에 넣는 것이 이 계정 규칙입니다.**

- 본문 파일에 `---` 한 줄을 넣으면 → 그 위는 본문, 아래는 **첫 댓글**이 됩니다. (그 글이 우선)
- `---` 가 없으면 → `accounts/ant_onio_k/reply.txt` 의 기본 댓글이 붙습니다.

```
겨울철 가습기, 물때 안 끼는 걸로 골랐어요.
---
이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.
가격·배송은 프로필 링크에서 👇
https://link.inpock.co.kr/ant_onio_k
```

`---` 는 **정확히 그 줄만** 있어야 합니다(앞뒤에 줄바꿈). `----` 나 ` --- ` 는 구분자로 보지 않습니다.

기본 댓글(`reply.txt`)은 `11-28` 확정한 순서대로 **공정위 고지 → 링크** 로 되어 있습니다.
글마다 가격·배송을 다르게 쓰려면 위처럼 `---` 로 직접 쓰세요.

## 4. 지금 바로 올려보기 / 수동 실행

- **Actions 탭 → threads → Run workflow → Run workflow(main)**
- 실행되면 로그에 `posted <글ID> ...` 또는 `SKIP/FAIL ...` 이 찍힙니다.
- 자동 30분 실행과 겹치지 않도록 동시 실행은 막아 두었습니다(한 회차씩 끝까지).

로컬에서 돌리려면 `accounts/ant_onio_k/token.json` 에 아래 JSON의 계정 부분만 저장하고 `python3 run.py`.

## 5. 처음 한 번 설정

### 5-1. `THREADS_ACCOUNTS` Secret (필수)

**Settings → Secrets and variables → Actions → New repository secret**

- 이름: `THREADS_ACCOUNTS`
- 값: 계정별 토큰 JSON. **키는 `accounts/` 폴더명과 같아야 합니다.**

```json
{"ant_onio_k": {"token": "THQVJ...", "user_id": "1234567890"}}
```

> `user_id` 는 숫자 문자열입니다(따옴표로 감싸 두세요). 토큰은 Meta 앱 대시보드의
> Threads API → **장기(long-lived) 액세스 토큰** 입니다. 60일짜리입니다.

### 5-2. `GH_PAT` Secret (선택 — 토큰 완전 자동 갱신용)

GitHub Actions 의 기본 `GITHUB_TOKEN` 은 **저장소 Secret 을 읽거나 고칠 권한이 없습니다.**
(이건 확인된 제약입니다. 그래서 Secrets API 를 쓰는 자동 갱신에는 별도 PAT 가 필요합니다.)

1. GitHub → Settings → Developer settings → **Personal access tokens → Fine-grained tokens → Generate new token**
2. Repository access: **Only select repositories → `hngil-ops/threads-auto`**
3. Permissions → Repository permissions → **Secrets: Read and write** (Metadata 는 자동 Read)
4. 만료일은 길게(예: 1년). 만료되면 갱신 워크플로우가 실패로 알려 줍니다.
5. 이 저장소 → Settings → Secrets and variables → Actions → New repository secret
   - 이름: `GH_PAT`, 값: 방금 만든 토큰

이게 있으면 매월 1·15일 워크플로우가 새 토큰을 받아 `THREADS_ACCOUNTS` 를 **자동으로 덮어씁니다.**
사람이 할 일은 없습니다.

## 6. 60일 토큰 갱신

스레드 장기 토큰은 **60일**이면 만료됩니다. `.github/workflows/refresh-token.yml` 이
**매월 1일·15일 09:00 (한국시간)** 에 아래를 합니다.

- `THREADS_ACCOUNTS` 안의 모든 계정 토큰에 대해
  `GET https://graph.threads.net/refresh_access_token?grant_type=th_refresh_token&access_token=...`
- 새 토큰으로 `/me` 를 불러 계정이 살아 있는지, 폴더명과 아이디가 맞는지 확인
- **`GH_PAT` 있음** → 새 토큰으로 `THREADS_ACCOUNTS` Secret 자동 갱신 ✅
- **`GH_PAT` 없음** → 갱신값을 저장할 수 없으므로 **"수동 갱신 필요"만 남기고 실패로 끝냅니다.**
  (저장소 소유자에게 GitHub 실패 알림 메일이 갑니다. Actions 실행 화면 Summary 에 방법이 적혀 있습니다.)

### 수동 갱신 (GH_PAT 없이 쓰는 경우)

1. 지금 토큰으로 새 토큰 받기

   ```
   curl "https://graph.threads.net/refresh_access_token?grant_type=th_refresh_token&access_token=<지금_토큰>"
   ```

2. 돌아온 JSON 의 `access_token` 으로 `THREADS_ACCOUNTS` Secret 의 해당 계정 `token` 값만 교체
3. Actions → threads-token-refresh → Run workflow 로 확인

로컬에서 토큰을 직접 다룰 때는 `--print` 로 새 JSON 전체를 볼 수 있습니다(화면 출력 전용).

```
THREADS_ACCOUNTS='{"ant_onio_k":{"token":"...","user_id":"..."}}' python3 scripts/refresh_tokens.py --print
```

### 꼭 알아 둘 것

- 갱신은 **토큰을 받은 지 24시간이 지난 뒤**부터 됩니다. 그래서 매월 1·15일, 즉 60일 중 두 번 돌립니다.
- **이미 만료된 토큰은 갱신(refresh)으로 살릴 수 없습니다.** Meta 앱 대시보드에서 장기 토큰을 새로 발급해
  Secret 을 바꿔야 합니다. (워크플로우가 실패로 알려 줍니다.)
- Actions 로그·Summary 에는 **토큰을 절대 찍지 않습니다.** 이 저장소가 public 이라 로그도 공개되기 때문입니다.
  끝 4자리만 표시합니다.

## 7. 이미지·캐러셀 규칙 (스레드 API 기준)

- 1장 → 이미지 글, **2~20장 → 넘겨보는 글(캐러셀)**. 1장짜리 캐러셀은 안 됩니다.
- 형식 JPEG·PNG, 장당 8MB 이하, 가로 최소 320px, 최대 4096×4096, sRGB.
- **1080×1350 (4:5)** 이 피드에서 가장 크게 보입니다. 정사각형은 1080×1080.
- 본문 500자, 링크는 글당 5개까지, 게시 한도는 계정당 24시간 250개(캐러셀 1개로 셈).
- 파일명은 영문·숫자·하이픈만. 한글·공백·괄호는 URL 에서 깨집니다.
- **같은 파일명으로 이미지를 덮어쓰지 마세요.** Threads 가 이전 파일을 캐시해 옛 이미지가 올라갈 수 있습니다.
  새 이미지는 새 이름(`card-1202.png`)으로.

## 8. 주의

- **이 저장소는 public 이어야 합니다.** Threads API 는 이미지를 공개 URL(`raw.githubusercontent.com`)로
  가져갑니다. 대신 **예약해 둔 이미지는 발행 전에 인터넷에 공개됩니다.** 민감한 사진은 올리지 마세요.
- 이미지를 푸시하지 않고 예약만 하면, 다음 회차에 `SKIP ... 이미지 없음` 이 찍히고 줄이 남습니다.
  이미지를 푸시하면 다음 회차에 올라갑니다.
- 발행 직후 Actions 가 `schedule.txt`·`done/` 을 커밋합니다. 작업 중에 `schedule.txt` 를 손댔다면
  충돌을 피하려고 워크플로우가 `pull --rebase` 후 푸시합니다. 그래도 충돌이 나면 그 회차는 실패로 남고
  다음 회차에 다시 시도합니다.
- Actions cron 은 UTC 기준이지만 30분 간격이라 한국 시간과 어긋나지 않습니다.
- **GitHub cron 은 약속이 아니라 '대기열에 넣는 것'입니다.** 트래픽이 몰리면(특히 매시 정각) 몇 분~수십 분 늦거나,
  심하면 그 회차가 통째로 빠집니다. 12:15 예약은 "12:15~13:00 사이"로 보세요. 정각(00분)보다 10~20분 어긋난 시각이
  덜 밀립니다. 분 단위로 정확해야 하는 날은 Actions 탭에서 수동 실행을 누르면 됩니다.
- 새로 만든 저장소는 GitHub 이 스케줄을 집어가는 데 시간이 걸릴 수 있습니다(수십 분~수 시간). 처음 며칠은
  Actions 탭에서 `schedule` 실행이 뜨는지 한 번씩 확인하세요.
- GitHub 의 무료 Actions 는 private 저장소에만 사용량 제한이 있습니다. 이 저장소는 public 이라 무료입니다.

## 9. 출처

- 원본: [seongji-code/trace-threads](https://github.com/seongji-code/trace-threads) — `run.py` 는 원본의 경로 규약과 동작
  (본문 파일 경로, `---` 첫 댓글, 탭 4칸 예약표, 캐러셀, 발행 후 `done/` 이동)을 그대로 쓰고, 토큰이 없을 때의
  오류 문구만 읽기 쉽게 바꿨습니다.
- 추가한 것: 30분 cron + 동시 실행 방지, `posts/` 정리, `@ant_onio_k` 계정/기본 댓글, 토큰 자동 갱신 워크플로우,
  발행 결과 커밋 단계(`scripts/publish.sh`) 분리.
- 워크플로우 yml 은 GitHub 웹 편집기로만 고칠 수 있었습니다(아래 '알려진 제한'). 웹 편집기는 줄바꿈마다 앞 줄 들여쓰기를 복사해
  블록 YAML 이 깨지기 때문에, `post.yml` 은 본문을 한 줄짜리 flow 표기(`jobs: {post: ...}`)로 쓰고 예약 트리거(`on:`)만
  블록으로 두어 **파일 맨 아래**에 두었습니다. 동작은 같습니다. 고칠 때는 `on:` 블록을 맨 아래에 그대로 두세요.
- 알려진 제한: Pickle 의 GitHub 앱 권한으로는 `.github/workflows/` 파일을 push 할 수 없습니다
  (`without workflows permission`). 이 두 파일은 저장소 주인 계정으로 웹에서 커밋했습니다.
