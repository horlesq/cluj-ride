#!/bin/bash
# Builds and deploys to Cloudflare Pages (project cluj-ride, https://cluj.horly.dev). The Pages token is copied to the server for the run and removed again.
. "$(dirname "${BASH_SOURCE[0]}")/host.env"; set -e; cd "$(dirname "$0")/.."; npx vite build | tail -1
scp -q "$CF_TOKEN_FILE" $GPU_HOST:/tmp/cfp_cluj
ssh $GPU_HOST "A=$CLOUDFLARE_ACCOUNT_ID D=$REPOS/cluj-ride/dist; "'chmod 600 /tmp/cfp_cluj; docker run --rm --name cluj-deploy -v $D:/d:ro -v /tmp/cfp_cluj:/t:ro -e CLOUDFLARE_ACCOUNT_ID=$A -e WRANGLER_SEND_METRICS=false node:22-bookworm sh -c "export CLOUDFLARE_API_TOKEN=\$(tr -d \"\\n\" < /t); cd /tmp && npx --yes wrangler@4 pages deploy /d --project-name cluj-ride --branch main --commit-dirty=true"; r=$?; rm -f /tmp/cfp_cluj; exit $r' 2>&1 | grep -E "Success|complete|rror"
