#!/bin/bash
# Game pictures for tools/walk.py on the server's GPU: tools/walk_shots.sh [area | v12,v13,...]   Env: AGAIN=1 takes existing ones again, DIST=dist folder, OUT=folder under build/walk. One GPU job at a time.
. "$(dirname "${BASH_SOURCE[0]}")/host.env"; exec 9>/tmp/cluj-gpu.lock; flock 9; R=$REPOS/cluj-ride; I=$1; [ -n "$I" ] || I=
ssh $GPU_HOST "docker run --rm --init --ipc=host --name cluj-walk --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all ${AGAIN:+-e AGAIN=1} -e QUERY='$QUERY' -v $R:/w:ro -v $R/build/walk:/out cluj-gpu python3 /w/tools/walk_shots.py /w/${DIST:-dist} /out/views.json /out/${OUT:-shot} $I" 2>&1 | grep -v PROXY_READY
