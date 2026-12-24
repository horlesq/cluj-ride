#!/bin/bash
# Runs a Blender script on horly-server (GPU if free): tools/bl.sh facades.py [args]. The repo is /w, output goes to /w/build.
s=$1; shift
[ "$s" = roofs.py ] && CPU=1; [ -n "$CPU" ] || { exec 9>/tmp/cluj-gpu.lock; flock 9; }      # one GPU job at a time; CPU=1 works without it, like the roofs
ssh horly-server "docker run --rm $([ -n "$CPU" ] && echo --name cluj-blender-${s%.py} || echo --gpus all --name cluj-blender-run) -v /home/horly/claude-work/repos/cluj-ride:/w cluj-blender --factory-startup -P /w/tools/blender/$s -- $*" 2>&1 | grep -v -E 'PROXY_READY|^Fra:|^Saved|^ ?Time:|^Blender quit|^$|Read blend|INFO  Draco|glTF 2.0|io_scene'
