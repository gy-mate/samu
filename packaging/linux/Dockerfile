# Builds Samu's Flatpak bundle for the container's architecture (linux/amd64 or linux/arm64).
# Briefcase only builds Flatpaks on a Linux host, so it runs inside this container; the README's
# "Linux Flatpak" section has the exact commands. flatpak-builder needs `docker run --privileged`.
FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        ca-certificates \
        dbus \
        flatpak \
        flatpak-builder \
        git \
        rsync \
        xauth \
        xvfb \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
RUN uv python install 3.15

# The repository is mounted read-only at /src and the bundle is copied to /out. The build runs
# on the container's own disk, as flatpak-builder needs extended attributes and hard links.
# After building, it runs the tests and starts the app headless for 20 s: `timeout` ending it
# (exit 124) means it was still running fine.
WORKDIR /build
CMD ["bash", "-euxo", "pipefail", "-c", "\
    rsync -a --exclude .venv --exclude build --exclude dist --exclude .git /src/ /build/ \
    && uv sync --frozen \
    && uv run pytest \
    && uv run briefcase package linux flatpak --no-input \
    && cp dist/*.flatpak /out/ \
    && flatpak install --user --noninteractive --reinstall --bundle dist/*.flatpak \
    && { xvfb-run -a dbus-run-session -- timeout 20 flatpak run hu.gymate.samu \
         2>&1 | tee /tmp/run.log || true; } \
    && ! grep -q Traceback /tmp/run.log"]
