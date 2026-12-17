ARG PYTHON_BASE=python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ARG RUNTIME_PLATFORM=linux/386
FROM --platform=$BUILDPLATFORM ${PYTHON_BASE} AS toolchain
RUN apt-get update && apt-get install -y --no-install-recommends g++-mingw-w64-i686-posix && rm -rf /var/lib/apt/lists/*

FROM toolchain AS compiler
COPY app/resources/native/WineHost.cpp /build/host.cpp
RUN i686-w64-mingw32-g++-posix -std=c++17 -Os -static -s -municode -o /build/host.exe /build/host.cpp -lole32 -luuid -ladvapi32

FROM scratch AS host
COPY --from=compiler /build/host.exe /Replay.exe

FROM --platform=$RUNTIME_PLATFORM ${PYTHON_BASE} AS runtime
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    wine32 xvfb cabextract innoextract unshield && rm -rf /var/lib/apt/lists/*
ENV WINEARCH=win32 WINEDEBUG=-all DISPLAY=:93 WINEDLLOVERRIDES="mscoree,mshtml=" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY docker/collect.sh /collect.sh
RUN sh /collect.sh

FROM runtime AS locales
RUN apt-get update && apt-get download locales && dpkg-deb -x locales*.deb / && \
    mkdir -p /locale && localedef --no-archive -i ru_RU -f UTF-8 /locale/ru_RU.utf8

FROM toolchain AS lean
COPY --from=runtime /bundle/ /bundle/
RUN find /bundle/usr/lib/i386-linux-gnu/wine/i386-windows -type f \( -name '*.exe' -o -name '*.dll' \) \
    -exec i686-w64-mingw32-strip --strip-debug {} \; && du -sh /bundle

FROM --platform=$RUNTIME_PLATFORM ${PYTHON_BASE} AS wine
COPY --from=lean /bundle/usr/ /usr/
COPY --from=lean /bundle/etc/ /etc/
COPY --from=lean /bundle/lib/ /usr/lib/
COPY --from=locales /locale/ /usr/lib/locale/
COPY --from=compiler /build/host.exe /app/host.exe
ENV WINEARCH=win32 WINEDEBUG=-all DISPLAY=:93 WINEDLLOVERRIDES="mscoree,mshtml=" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp/user WINEPREFIX=/tmp/user/prefix
WORKDIR /app
USER 10001:10001

FROM wine AS replay
USER root
RUN install -d -o 10001 -g 10001 -m 755 /data /ipc && touch /data/.replay /ipc/.replay
ENV SAPI4_REPLAY_HOME=/data REPLAY_EXTENDED=1 REPLAY_HOST=/app/host.exe \
    REPLAY_WINE_BIN=/usr/lib/wine/wine REPLAY_PREFIX=/tmp/user/prefix
COPY app/ /app/app/
COPY docker/entrypoint.sh /app/entrypoint.sh
USER 10001:10001
CMD ["sh", "/app/entrypoint.sh"]
