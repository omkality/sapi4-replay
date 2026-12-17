#!/bin/sh
set -eu
umask 077
mkdir -p "$WINEPREFIX" "$HOME"
Xvfb "$DISPLAY" -screen 0 640x480x16 -nolisten tcp >/tmp/xvfb.log 2>&1 &
/usr/lib/wine/wineserver -p
/usr/lib/wine/wine wineboot -u >/tmp/wineboot.log 2>&1
exec python -m sapi4_replay.server
