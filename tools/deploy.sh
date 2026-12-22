#!/bin/bash
# Builds and deploys to Cloudflare Pages (project cluj-ride, https://cluj.horly.dev). The Pages token is copied to the server for the run and removed again.
set -e; cd "$(dirname "$0")/.."; npx vite build | tail -1
scp -q ~/.secrets/cf_pages_edit horly-server:/tmp/cfp_cluj
ssh horly-server 'chmod 600 /tmp/cfp_cluj; docker run --rm --name cluj-deploy -v /home/horly/claude-work/repos/cluj-ride/dist:/d:ro -v /tmp/cfp_cluj:/t:ro -e CLOUDFLARE_ACCOUNT_ID=478bcdf78b645a60aa17515ff5d79ed2 -e WRANGLER_SEND_METRICS=false node:22-bookworm sh -c "export CLOUDFLARE_API_TOKEN=\$(tr -d \"\\n\" < /t); cd /tmp && npx --yes wrangler@4 pages deploy /d --project-name cluj-ride --branch main --commit-dirty=true"; r=$?; rm -f /tmp/cfp_cluj; exit $r' 2>&1 | grep -E "Success|complete|rror"
