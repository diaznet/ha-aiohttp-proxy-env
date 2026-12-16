#!/bin/bash
# Open an issue when the tests fail with a Home Assistant version, and close
# it when they pass again:  report.sh failure|success
#
# Needs GH_TOKEN, VERSION, RUN_URL, and for a failure test.log.
# One issue per version: a version that keeps failing is not reported again.
set -euo pipefail
label=ha-compatibility
title="Fails with Home Assistant $VERSION"
number=$(gh issue list --state open --label "$label" --limit 100 --json number,title \
    --jq ".[] | select(.title == \"$title\") | .number" 2> /dev/null | head -n 1 || true)

case $1 in
failure)
    if [ -n "$number" ]; then
        echo "Already reported in #$number"
        exit 0
    fi
    gh label create "$label" --color D93F0B --force \
        --description "The integration fails with a Home Assistant release"
    {
        echo "The tests fail with Home Assistant \`$VERSION\`."
        echo
        echo "Run: $RUN_URL"
        echo
        echo "If the **baseline** scenario fails, Home Assistant may now follow the"
        echo "proxy environment variables itself, which would make this integration"
        echo "unnecessary. If the **patched** one fails, an internal it relies on"
        echo "has probably changed: see AGENTS.md."
        echo
        echo '<details><summary>Test output (last 150 lines)</summary>'
        echo
        echo '```'
        tail -n 150 test.log | sed 's/\x1b\[[0-9;]*m//g'
        echo '```'
        echo
        echo '</details>'
        echo
        echo "This issue closes itself once the tests pass with this version."
    } > issue.md
    gh issue create --title "$title" --label "$label" --body-file issue.md
    ;;
success)
    if [ -n "$number" ]; then
        gh issue close "$number" --comment "The tests pass with Home Assistant \`$VERSION\` now: $RUN_URL"
    fi
    ;;
esac
