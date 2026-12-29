#!/bin/bash
# 뉴스를 수집하고 웹페이지와 결과를 GitHub의 data 브랜치에 올린다. GitHub Pages가 이 브랜치를 보여준다.
# 웹페이지는 main 에 커밋된 docs/index.html 을 쓰므로, 고치는 중인 화면은 공개되지 않는다.
# 작업 중인 브랜치, 스테이징, 커밋은 건드리지 않는다. GitHub Actions가 업로드에 쓰고, Mac에서 직접 실행할 수도 있다.
cd "$(dirname "$0")/.." || exit 1
PYTHON="${PYTHON:-/Library/Frameworks/Python.framework/Versions/3.12/bin/python3}"
export GIT_TERMINAL_PROMPT=0
REF=refs/heads/data

echo "== $(date '+%Y-%m-%d %H:%M:%S')"
"$PYTHON" -m stock_signal.news
collected=$?

# 결과 파일의 갱신 시각(UTC). 형식이 같아서 글자 순서가 곧 시간 순서다.
updated() { grep -m1 -o '"updated": *"[^"]*"' | cut -d'"' -f4; }

# 수집에 실패해도 지난번에 못 올린 결과가 있으면 올린다.
upload() {
  local remote parent="" blob page privacy empty prices="" tree commit
  [ -f docs/data.json ] || { echo "올릴 결과가 없습니다."; return 1; }
  remote=$(git ls-remote origin "$REF") || return 1
  if [ -n "$remote" ]; then
    parent=${remote%%[[:space:]]*}
    git fetch -q origin "$REF" || return 1
    # 다른 곳(GitHub Actions나 Mac)에서 더 새로운 결과를 올렸으면 덮어쓰지 않고 그 결과를 받아 쓴다.
    if [[ "$(git show "$parent:data.json" 2>/dev/null | updated)" > "$(updated < docs/data.json)" ]]; then
      echo "GitHub의 결과가 더 새로워서 그대로 둡니다."
      git show "$parent:data.json" > docs/data.json
    fi
  fi
  blob=$(git hash-object -w docs/data.json) || return 1
  page=$(git rev-parse --verify -q refs/heads/main:docs/index.html) || return 1
  privacy=$(git rev-parse --verify -q refs/heads/main:docs/privacy.html)  # 아직 없으면 빼고 올린다
  empty=$(git hash-object -w --stdin </dev/null) || return 1
  # 종가는 GitHub Actions만 새로 받는다(NEW_PRICES=1). 그 밖에는 올라가 있는 종가를 그대로 둔다.
  if [ -n "$NEW_PRICES" ] && [ -f docs/prices.json ]; then
    prices=$(git hash-object -w docs/prices.json) || return 1
  elif [ -n "$parent" ] && prices=$(git rev-parse --verify -q "$parent:prices.json"); then
    git cat-file blob "$prices" > docs/prices.json
  fi
  tree=$(printf '100644 blob %s\t%s\n' "$empty" .nojekyll "$blob" data.json "$page" index.html ${privacy:+"$privacy" privacy.html} ${prices:+"$prices" prices.json} | git mktree) || return 1
  if [ -n "$parent" ] && [ "$(git rev-parse "$parent^{tree}")" = "$tree" ]; then
    echo "GitHub에 이미 최신 결과가 있습니다."
    return 0
  fi
  commit=$(git commit-tree "$tree" ${parent:+-p "$parent"} -m "뉴스 데이터 갱신") || return 1
  git push -q origin "$commit:$REF" || return 1
  echo "GitHub에 올렸습니다."
}

upload || { echo "GitHub에 올리지 못했습니다. 다음 수집 때 다시 시도합니다."; exit 1; }
exit $collected
