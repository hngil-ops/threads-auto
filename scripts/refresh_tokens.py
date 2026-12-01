#!/usr/bin/env python3
"""THREADS_ACCOUNTS 안의 모든 계정 토큰(60일)을 연장한다.

흐름
- 계정마다 GET https://graph.threads.net/refresh_access_token?grant_type=th_refresh_token
  → 새 토큰과 남은 기간(expires_in, 초)을 받는다.
- 새 토큰으로 /me 를 한 번 불러 계정이 살아 있는지, 폴더명과 같은 아이디인지 확인한다.
- GH_PAT Secret 이 있으면 → 새 토큰을 저장소 Secret `THREADS_ACCOUNTS` 에 다시 넣는다(완전 자동).
- GH_PAT 이 없으면 → GitHub Actions 의 기본 토큰으로는 저장소 Secret 을 고칠 수 없으므로
  갱신값을 반영하지 못한다. 이때는 "수동 갱신 필요"만 남기고 실패로 끝낸다(저장소 소유자에게
  실패 메일이 간다). 이 저장소는 public 이라 Actions 로그·Summary 를 누구나 볼 수 있으므로
  토큰 값은 어떤 경우에도 출력하지 않는다. 끝 4자리만 표시한다.

로컬에서 직접 돌릴 때
    THREADS_ACCOUNTS='{...}' python3 scripts/refresh_tokens.py --print
    → 갱신된 JSON 전체를 화면에 찍는다. (로컬 전용, Actions 에서는 절대 쓰지 않음)
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

GRAPH = "https://graph.threads.net"
KST = timezone(timedelta(hours=9))
SECRET_NAME = "THREADS_ACCOUNTS"


def say(text=""):
    print(text, flush=True)


def summary(md):
    """Actions 실행 화면의 Summary 에 남긴다. (로컬이면 그냥 넘어간다)"""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(md + "\n")


def get_json(url):
    try:
        with urllib.request.urlopen(url) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # 실패 이유는 본문에 담겨 온다
        raise RuntimeError(f"{e.code} {e.read().decode()[:400]}") from None


def refresh(token):
    query = urllib.parse.urlencode({"grant_type": "th_refresh_token", "access_token": token})
    return get_json(f"{GRAPH}/refresh_access_token?{query}")


def whoami(token):
    query = urllib.parse.urlencode({"fields": "id,username", "access_token": token})
    return get_json(f"{GRAPH}/v1.0/me?{query}")


def set_secret(repo, value, pat):
    """GH_PAT 으로 저장소 Secret 을 덮어쓴다. 값은 stdin 으로만 넘긴다."""
    env = dict(os.environ)
    env["GH_TOKEN"] = pat
    env.pop("GITHUB_TOKEN", None)
    done = subprocess.run(
        ["gh", "secret", "set", SECRET_NAME, "-R", repo],
        input=value, text=True, capture_output=True, env=env,
    )
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout).strip()[:400])


MANUAL = """### 수동으로 갱신하는 방법

1. 지금 쓰는 토큰으로 새 토큰을 받는다 (터미널·PowerShell):

   ```
   curl "https://graph.threads.net/refresh_access_token?grant_type=th_refresh_token&access_token=<지금_토큰>"
   ```

   → 돌아온 JSON 의 `access_token` 이 새 토큰이다.

2. GitHub → 이 저장소 → **Settings → Secrets and variables → Actions → `THREADS_ACCOUNTS` → Update**
   → JSON 안의 해당 계정 `token` 값만 새 토큰으로 바꿔 저장한다.

3. 이 워크플로우를 한 번 더 실행해 초록불이 되는지 확인한다.

한 번 등록해 두면 다음부터 자동으로 돌게 하려면 `GH_PAT` Secret 을 추가한다
(README 의 '토큰 갱신' 절 참고)."""


def main():
    show = "--print" in sys.argv
    raw = os.environ.get(SECRET_NAME, "").strip()
    pat = os.environ.get("GH_PAT", "").strip()
    repo = os.environ.get("REPO") or os.environ.get("GITHUB_REPOSITORY", "")

    if not raw:
        say(f"{SECRET_NAME} Secret 이 비어 있습니다.")
        summary(f"## ❌ `{SECRET_NAME}` Secret 이 없습니다\n\n"
                "Meta 앱에서 계정 토큰을 발급해 아래 형식으로 등록한 뒤 다시 실행하세요.\n\n"
                "```json\n{\"ant_onio_k\": {\"token\": \"THQVJ...\", \"user_id\": \"1234567890\"}}\n```")
        sys.exit(1)

    try:
        accounts = json.loads(raw)
    except json.JSONDecodeError as e:
        say(f"{SECRET_NAME} 가 JSON 이 아닙니다: {e}")
        summary(f"## ❌ `{SECRET_NAME}` 값이 JSON 이 아닙니다\n\n`{e}`")
        sys.exit(1)

    if not accounts:
        say("계정이 하나도 없습니다.")
        summary(f"## ❌ `{SECRET_NAME}` 안에 계정이 없습니다")
        sys.exit(1)

    rows, merged, failures, refreshed = [], {}, [], 0

    for name, account in accounts.items():
        old_token = account.get("token", "")
        try:
            got = refresh(old_token)
        except Exception as e:
            failures.append(name)
            rows.append(f"| `{name}` | ❌ 실패 | {e} |")
            merged[name] = account  # 실패한 계정은 기존 값을 그대로 둔다
            say(f"FAIL {name}: {e}")
            continue

        new_token = got["access_token"]
        seconds = int(got.get("expires_in", 60 * 86400))
        days = round(seconds / 86400)
        until = (datetime.now(KST) + timedelta(seconds=seconds)).strftime("%Y-%m-%d")

        note = ""
        try:
            me = whoami(new_token)
            username, uid = me.get("username", "?"), str(me.get("id", ""))
            note = f"@{username}"
            if str(account.get("user_id", "")) and uid != str(account["user_id"]):
                note += f" (⚠️ user_id 불일치: {account['user_id']} → {uid})"
            if username != name:
                note += f" (⚠️ 폴더명 `{name}` 과 아이디 불일치)"
        except Exception as e:
            note = f"(/me 확인 실패: {e})"

        merged[name] = {"token": new_token, "user_id": account.get("user_id", "")}
        refreshed += 1
        rows.append(f"| `{name}` | ✅ 갱신 | 끝 4자리 `…{new_token[-4:]}` · {days}일 뒤 만료({until}) · {note} |")
        say(f"OK {name}: {days}일 뒤 만료({until}) {note}")

    payload = json.dumps(merged, ensure_ascii=False, separators=(",", ":"))

    if show:  # 로컬 전용
        say()
        say(payload)
        sys.exit(0)

    headline = "# Threads 토큰 갱신"
    table = "\n".join(["", "| 계정 | 결과 | 내용 |", "|---|---|---|"] + rows)
    summary(headline + "\n" + table)

    if refreshed and not pat:
        summary("\n## ⚠️ `GH_PAT` Secret 이 없어 새 토큰을 저장하지 못했습니다\n\n"
                "이번 회차에 받은 새 토큰은 폐기했습니다(기존 토큰은 원래 만료일까지 그대로 유효).\n\n"
                + MANUAL)
        say("GH_PAT 없음: 새 토큰을 저장하지 못했습니다. 수동 갱신이 필요합니다.")
        sys.exit(1)

    if refreshed:
        try:
            set_secret(repo, payload, pat)
        except Exception as e:
            summary(f"\n## ❌ Secret 자동 갱신 실패\n\n`{e}`\n\nGH_PAT 권한(해당 저장소 **Secrets: Read and write**)을 확인하세요.\n\n" + MANUAL)
            say(f"secret set 실패: {e}")
            sys.exit(1)
        summary(f"\n✅ `{SECRET_NAME}` Secret 을 새 토큰으로 자동 갱신했습니다. 다음 회차 발행부터 새 토큰이 쓰입니다.")
        say(f"secret {SECRET_NAME} updated")

    if failures:
        summary(f"\n## ❌ 갱신하지 못한 계정: {', '.join(failures)}\n\n"
                "토큰이 이미 만료됐다면 refresh 로는 살릴 수 없습니다. Meta 앱 대시보드에서 "
                "새 장기 토큰을 발급해 Secret 값을 바꿔 주세요.\n\n" + MANUAL)
        sys.exit(1)

    say("done")


if __name__ == "__main__":
    main()
