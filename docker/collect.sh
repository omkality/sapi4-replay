#!/bin/sh
# Copy the Wine runtime, headless X server, unpackers and their shared libraries.
set -eu
cd /
mkdir -p /bundle
for path in /usr/lib/wine /usr/lib/i386-linux-gnu/wine /usr/share/wine /usr/share/X11 \
    /usr/bin/Xvfb /usr/bin/xkbcomp /usr/bin/cabextract /usr/bin/innoextract /usr/bin/unshield \
    /etc/fonts /usr/share/fontconfig /usr/share/doc/wine32 /usr/share/doc/libwine \
    /usr/share/doc/cabextract /usr/share/doc/innoextract /usr/share/doc/unshield; do
    cp -a --parents "$path" /bundle/
done
# Wine loads some of its Unix libraries dynamically.
{
    for bin in /usr/lib/wine/wine /usr/lib/wine/wineserver32 /usr/bin/Xvfb /usr/bin/xkbcomp \
               /usr/bin/cabextract /usr/bin/innoextract /usr/bin/unshield \
               /usr/lib/i386-linux-gnu/wine/i386-unix/*.so \
               /usr/lib/i386-linux-gnu/libX*.so.* /usr/lib/i386-linux-gnu/libfontconfig.so.* \
               /usr/lib/i386-linux-gnu/libasound.so.* /usr/lib/i386-linux-gnu/libfreetype.so.*; do
        case "$bin" in *opengl32*|*winevulkan*|*winegstreamer*|*libXvMC*) continue ;; esac
        if test -f "$bin"; then
            echo "$bin"
            ldd "$bin" | awk '/=> \// {print $3}'
        fi
    done
} | sort -u | while read -r lib; do
    case "$lib" in */libc.so.*|*/ld-linux*|*/libm.so.*|*/libpthread.so.*|*/libdl.so.*|*/librt.so.*) continue ;; esac
    cp -L --parents "$lib" /bundle/
done
cp -a --parents /usr/share/alsa /bundle/
du -sh /bundle/*
