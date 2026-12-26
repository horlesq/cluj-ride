#!/bin/bash
# Tests the copy of the repo it lies in, so git worktrees next to the main one work too. DIST=dist2 tests another build in the same way (old against new). PY=play.py runs that file in tools/ instead of gpu.py.
# Runs tools/gpu.py on horly-server's GPU. Pictures land in ~/work/repos/.tools/cluj-gpu. See gpu.py for the job syntax.
exec 9>/tmp/cluj-gpu.lock; flock 9      # one GPU job at a time
cd "$(dirname "$0")" && printf '%s\n' "$@" > .gpu-args
ENVS=""; for v in MEM BROWSER SIZE QUERY SW ANGLE TOUCH NOAUTO CAP SITE; do [ -n "${!v}" ] && ENVS="$ENVS -e $v='${!v}'"; done
R=/home/horly/claude-work/repos; N=$(basename "$(cd .. && pwd)"); O=cluj-gpu${N#cluj-ride}; mkdir -p ../../.tools/$O
ssh horly-server "docker run --rm --init --ipc=host --name cluj-gpu-test --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all $ENVS -v $R/$N:/w:ro -v $R/.tools/$O:/out cluj-gpu bash -c 'mapfile -t A < /w/tools/.gpu-args; timeout -k 5 ${LIMIT:-900} python3 /w/tools/${PY:-gpu.py} /w/${DIST:-dist} /out \"\${A[@]}\"'" 2>&1 | grep -v PROXY_READY
