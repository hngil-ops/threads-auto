#!/usr/bin/env python3
"""schedule.txt 에서 시각이 지난 예약을 Threads에 올린다. cron이 30분마다 부른다.

schedule.txt 한 줄 (탭 구분):
    <ISO시각>  <계정명>  <본문파일>  <이미지|->

시각은 한국 시간이면 뒤에 +09:00 을 붙인다. 예: 2026-09-05T21:00:00+09:00

올라간 줄은 예약표에서 지우고 본문·이미지를 done/ 으로 옮긴다. 다음 회차엔 그 줄이
없으므로 같은 글이 두 번 올라갈 수 없다. 실패한 줄은 그대로 남아 다음 회차에 다시 시도한다.
"""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
SCHEDULE = ROOT / "schedule.txt"
IMAGES = ROOT / "images"
DONE = ROOT / "done"
BASE = "https://graph.threads.net/v1.0"


def raw_base():
    """이미지를 스레드가 가져갈 공개 주소. Actions면 환경변수, 로컬이면 git remote에서 뽑는다."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    if not repo:
        url = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"],
                             capture_output=True, text=True).stdout.strip()
        repo = url.removesuffix(".git").split("github.com")[-1].lstrip(":/")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/images"


def api(path, token, get=False, **params):
    """API 호출. GET은 본문을 못 읽고 190을 내주므로 반드시 쿼리로 보낸다."""
    params["access_token"] = token
    query = urllib.parse.urlencode(params)
    url = f"{BASE}/{path}"
    req = (urllib.request.Request(f"{url}?{query}") if get
           else urllib.request.Request(url, data=query.encode()))
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # 실패 이유는 본문에 담겨 온다
        raise RuntimeError(f"{e.code} {e.read().decode()[:800]}") from None


def wait_ready(container, token, tries=20):
    """컨테이너가 FINISHED 될 때까지 기다린다. 여러 장은 묶기 전에 반드시 확인해야 한다."""
    for _ in range(tries):
        st = api(container, token, get=True, fields="status")
        if st.get("status") == "FINISHED":
            return
        if st.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container}: {st}")
        time.sleep(5)
    raise RuntimeError(f"container {container}: 준비 안 됨")


def creds(account):
    """계정별 토큰. THREADS_ACCOUNTS(JSON) 우선, 없으면 로컬 accounts/<계정>/token.json."""
    blob = os.environ.get("THREADS_ACCOUNTS")
    if blob:
        data = json.loads(blob)
        if account not in data:
            raise RuntimeError(f"THREADS_ACCOUNTS 에 '{account}' 계정이 없습니다")
        a = data[account]
    else:
        f = ROOT / "accounts" / account / "token.json"
        if not f.exists():
            raise RuntimeError("THREADS_ACCOUNTS Secret(또는 accounts/<계정>/token.json)이 없습니다")
        a = json.loads(f.read_text(encoding="utf-8"))
    return a["token"], a["user_id"]


def fixed_reply(account):
    """계정 고정 답글. 본문에 ---로 직접 쓰면 그쪽이 우선한다."""
    f = ROOT / "accounts" / account / "reply.txt"
    return f.read_text(encoding="utf-8").strip() if f.exists() else None


def publish(account, text, images, reply=None):
    token, user = creds(account)
    base = raw_base()
    if len(images) > 1:  # 여러 장: 장마다 컨테이너를 만들고 전부 준비된 뒤 묶는다
        items = [api(f"{user}/threads", token, image_url=f"{base}/{i}",
                     media_type="IMAGE", is_carousel_item="true")["id"] for i in images]
        for i in items:
            wait_ready(i, token)
        kind = {"media_type": "CAROUSEL", "children": ",".join(items)}
    elif images:
        kind = {"media_type": "IMAGE", "image_url": f"{base}/{images[0]}"}
    else:
        kind = {"media_type": "TEXT"}

    container = api(f"{user}/threads", token, text=text, **kind)["id"]
    wait_ready(container, token)
    post_id = api(f"{user}/threads_publish", token, creation_id=container)["id"]
    if reply:  # 답글도 본문과 똑같이 컨테이너→발행 2단계
        c = api(f"{user}/threads", token, media_type="TEXT", text=reply,
                reply_to_id=post_id)["id"]
        wait_ready(c, token)
        api(f"{user}/threads_publish", token, creation_id=c)
    return post_id


def parse(line):
    """한 줄을 (시각, 계정, 본문파일, 이미지목록)으로 푼다."""
    f = line.split("\t")
    imgs = [] if len(f) < 4 or f[3].strip() in ("", "-") else f[3].strip().split(",")
    return f[0].strip(), f[1].strip(), f[2].strip(), imgs


def main():
    if not os.environ.get("GITHUB_ACTIONS"):
        subprocess.run(["git", "-C", str(ROOT), "pull", "--quiet", "--rebase"], check=False)
    if not SCHEDULE.exists():
        return
    now = datetime.now(timezone.utc)
    kept, changed = [], False

    for line in SCHEDULE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            kept.append(line)
            continue
        when, account, textfile, imgs = parse(line)
        if datetime.fromisoformat(when) > now:
            kept.append(line)
            continue

        body, _, inline = (ROOT / textfile).read_text(encoding="utf-8").partition("\n---\n")
        body, inline = body.strip(), inline.strip()

        # 이미지가 아직 없으면 건너뛴다. 예약은 남아 다음 회차에 다시 본다.
        missing = [i for i in imgs if not (IMAGES / i).exists()]
        if missing:
            print(f"SKIP {account} {textfile}: 이미지 없음 {missing}", flush=True)
            kept.append(line)
            continue

        try:
            post_id = publish(account, body, imgs, inline or fixed_reply(account))
        except Exception as e:  # 실패한 줄은 남겨 다음 회차에 재시도
            print(f"FAIL {account} {textfile}: {e}", flush=True)
            kept.append(line)
            continue

        print(f"posted {post_id} {account} {textfile}", flush=True)
        DONE.mkdir(exist_ok=True)
        (DONE / "images").mkdir(exist_ok=True)
        shutil.move(ROOT / textfile, DONE / Path(textfile).name)
        for i in imgs:
            shutil.move(IMAGES / i, DONE / "images" / i)
        changed = True

    if changed:
        SCHEDULE.write_text("\n".join(kept) + "\n", encoding="utf-8")
        sync()


def sync():
    """게시 결과를 리포에 반영해 다른 기기와 맞춘다. Actions에선 워크플로가 한다."""
    if os.environ.get("GITHUB_ACTIONS"):
        return
    git = ["git", "-C", str(ROOT)]
    subprocess.run(git + ["add", "-A"], check=False)
    subprocess.run(git + ["commit", "--quiet", "-m", "posted"], check=False)
    subprocess.run(git + ["push", "--quiet"], check=False)


if __name__ == "__main__":
    main()
