#!/usr/bin/env bash
# Run from clean master after merging the review branch; releases only.
set -euo pipefail
shopt -s nullglob
export GH_PAGER=cat
REPO=actionanand/localtell-data
BUNDLE="$(realpath "$1")"
CAND="$BUNDLE/candidate"
DOC="$PWD/documentation/reviews/nepal-maldives-v1"
test "$(git branch --show-current)" = master
test -z "$(git status --porcelain)"
git pull --ff-only
test -z "$(git status --porcelain)"
gh auth status
(cd "$BUNDLE" && sha256sum -c SHA256SUMS --quiet)
(cd "$CAND" && sha256sum -c "$DOC/SHA256SUMS" --quiet)
git show HEAD:catalog/countries-soi-v1.json | cmp - "$BUNDLE/input/countries-soi-v1.json"
WORK=$(mktemp -d)
trap 'rm -rf -- "$WORK"' EXIT
mkdir "$WORK/NP" "$WORK/MV"
cp "$BUNDLE/input/countries-soi-v1.json" "$WORK/"
for CC in NP MV; do
  case "$CC" in NP) BASE=country-np-v2;; MV) BASE=country-mv-v1;; esac
  gh release download "$BASE" --repo "$REPO" --dir "$WORK/$CC" --pattern "manifest-$CC.json" --pattern "$CC-*.db.gz"
  PYTHON=python3 bash scripts/countries/run_india_priority_guard.sh "$WORK/$CC/manifest-$CC.json" "$WORK/$CC" "$WORK/guard-$CC.json"
done
python3 scripts/stage_nepal_maldives_languages.py --base-dir "$WORK" --prior-catalog "$WORK/countries-soi-v1.json" --verify-dir "$CAND"
COMMIT=$(git rev-parse HEAD)
for CC in NP MV; do
  TAG="localized-names-${CC,,}-v1"
  if gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1; then
    echo "$TAG already exists; inspect before continuing"; exit 1
  fi
done
echo "35 complete language sidecars. Generated phonetic spellings remain subject to native-speaker review."
read -r -p "Type publish-nepal-maldives to publish: " ANSWER
test "$ANSWER" = publish-nepal-maldives
for CC in NP MV; do
  TAG="localized-names-${CC,,}-v1"
  ASSETS=("$CAND/$CC"-*.db.gz)
  case "$CC" in NP) test "${#ASSETS[@]}" -eq 14;; MV) test "${#ASSETS[@]}" -eq 21;; esac
  gh release create "$TAG" "${ASSETS[@]}" --repo "$REPO" --target "$COMMIT" --draft --title "$TAG" --notes "Names-only schema-1 sidecars. Exact geographic base bindings. Generated display names remain subject to linguistic review."
  for PHASE in draft published; do
    if [ "$PHASE" = published ]; then gh release edit "$TAG" --repo "$REPO" --draft=false; fi
    CHECK="$WORK/$CC-$PHASE"; mkdir "$CHECK"
    gh release download "$TAG" --repo "$REPO" --dir "$CHECK"
    test "$(find "$CHECK" -maxdepth 1 -type f | wc -l)" -eq "${#ASSETS[@]}"
    for a in "${ASSETS[@]}"; do cmp "$a" "$CHECK/$(basename "$a")"; done
    echo "PASS $TAG $PHASE: exact reviewed assets"
  done
done
echo "Both releases verified; no catalog activation. Return verification output before enabling."
