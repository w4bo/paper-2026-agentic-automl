#!/usr/bin/env bash
# Builds <main>-diff.pdf: the main paper with changes marked (latexdiff) w.r.t. git revision $DIFF_BASE.
# Runs TeX inside the same image used by DanySK/compile-latex-action, so no local TeX install is needed.
set -euo pipefail
: "${DIFF_BASE:?DIFF_BASE must be set to a git revision (hash or tag)}"
IMAGE="${LATEX_IMAGE:-danysk/compile-latex-action:2.3.1}"
MAIN=paper-2026-agentic-automl-main
OLD=.diff-base
rm -rf "$OLD" && mkdir "$OLD"
git archive "$DIFF_BASE" | tar -x -C "$OLD"
docker run --rm --entrypoint bash -v "$PWD:$PWD" -w "$PWD" "$IMAGE" -c "
  latexdiff --flatten '$OLD/$MAIN.tex' '$MAIN.tex' > '$MAIN-diff.tex' &&
  latexmk -pdf -f -interaction=nonstopmode '$MAIN-diff.tex'"
test -s "$MAIN-diff.pdf"
