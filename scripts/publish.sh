#!/usr/bin/env bash
# 발행 결과(schedule.txt·done/)를 저장소에 커밋·푸시한다. post.yml 워크플로우가 부른다.
set -e
date -u > done/.last-run  # TEMP: 푸시 권한 확인용
git config user.name github-actions
git config user.email github-actions@github.com
git add -A
if git diff --staged --quiet; then
  echo "바뀐 예약 없음"
  exit 0
fi
git commit --allow-empty -m "posted: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
# 그 사이 사람이 푸시했을 수 있으니 얹고 올린다
git pull --rebase --quiet origin "${GITHUB_REF_NAME}" || true
git push
