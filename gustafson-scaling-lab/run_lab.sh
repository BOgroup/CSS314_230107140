#!/usr/bin/env bash
# Execute real experiments locally and commit each task immediately.
set -euo pipefail
cd "$(dirname "$0")"
if [[ ${1:-} == --smoke ]]; then
    for script in task1_mc.py task2_membw.py task3_serial_dom.py task4_nbody_weak.py; do
        python3 "$script" --smoke
    done
    echo 'Smoke tests passed. No submission telemetry was generated.'
    exit 0
fi
if [[ ${1:-} != '' ]]; then echo 'Usage: bash run_lab.sh [--smoke]' >&2; exit 2; fi
command -v git >/dev/null
command -v python3 >/dev/null
if [[ ! -d .git ]]; then git init -b main; fi
if ! git var GIT_AUTHOR_IDENT >/dev/null 2>&1 || ! git var GIT_COMMITTER_IDENT >/dev/null 2>&1; then
    echo 'Configure your own Git identity in this repository first:' >&2
    echo 'git config user.name "Your Name"; git config user.email "your-email@example.com"' >&2
    exit 1
fi
if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
    git add .gitignore README.md common.py task*.py verify_gustafson.py run_lab.sh logs/.gitkeep calibration/.gitkeep
    git commit -m 'Initialize Gustafson weak-scaling laboratory'
fi
scripts=(task1_mc.py task2_membw.py task3_serial_dom.py task4_nbody_weak.py)
for i in 1 2 3 4; do
    python3 "${scripts[$((i-1))]}"
    git add "logs/task$i.jsonl" "calibration/task$i.jsonl"
    if ! git diff --cached --quiet; then git commit -m "Complete Task $i: real measured telemetry"; fi
done
python3 verify_gustafson.py | tee RESULTS.txt
# Audit actual elapsed commit chronology, without changing dates or history.
commit_count=$(git rev-list --count HEAD)
first_commit=$(git log --reverse --format=%ct | head -n 1)
last_task_commit=$(git log -1 --format=%ct)
if [[ $commit_count -lt 5 || $((last_task_commit-first_commit)) -lt 5700 ]]; then
    echo 'Git chronology check failed: need at least five pre-results commits spanning 95 minutes.' >&2
    exit 1
fi
git add RESULTS.txt
if ! git diff --cached --quiet; then git commit -m 'Verify all trials and capture terminal results'; fi
echo 'Local verification complete. Review git log, create an empty remote repository, and push.'
git log --format='%h %ai %s' -6
