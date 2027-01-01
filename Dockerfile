# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e

# Portable baseline CPU target avoids SIGILL on older x86-64 VMs and Armv8.0 CPUs.
ARG BLOOD_CPU=generic
ARG VERSION=dev
ARG VCS_REF=unknown
ARG BUILD_DATE=""

# Placeholder stage overridden in CI via `--build-context bin=./dist/bin` for *-prebuilt targets.
FROM scratch AS bin

# ------------------------------------------------------------------------------
# Pinned multi-arch (linux/amd64 + linux/arm64) base images (glibc 2.36 / GCC 12).
# Referenced directly in FROM (never via ARG) so Dependabot updates digests weekly.
# ------------------------------------------------------------------------------
FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c AS debian-base
FROM gcr.io/distroless/cc-debian12:nonroot@sha256:9dac0a79194e45a7da0158a9c6da57b217585af0786db3845d1f0ec1a0dd182f AS distroless-base-img

# ------------------------------------------------------------------------------
# Pure-Python 3.9 stdlib extractor (runs on native BUILDPLATFORM — zero QEMU).
# Extracts ONLY pure .py files (~2 MB compressed, zero CPython binaries/.so/CVEs)
# so json, threading, tempfile, dataclasses, pathlib, sqlite3 SELECT, etc. work
# out of the box in both distroless and slim images.
# Also stages /rootfs/work owned by 65532:65532 and PSF-2.0 LICENSE.txt.
# ------------------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM python:3.9-slim-bookworm@sha256:a02e9c5406c416c504d6c9a1a306ff4080c3173f1008d192f953bd20382a2d5c AS py39-stdlib

RUN mkdir -m 0755 -p /stdlib/python3.9 /rootfs/work && \
    chown 65532:65532 /rootfs/work && \
    cp -a /usr/local/lib/python3.9/. /stdlib/python3.9/ && \
    rm -rf \
      /stdlib/python3.9/test \
      /stdlib/python3.9/tkinter \
      /stdlib/python3.9/idlelib \
      /stdlib/python3.9/ensurepip \
      /stdlib/python3.9/turtledemo \
      /stdlib/python3.9/pydoc_data \
      /stdlib/python3.9/distutils \
      /stdlib/python3.9/lib2to3 \
      /stdlib/python3.9/venv \
      /stdlib/python3.9/lib-dynload \
      /stdlib/python3.9/site-packages \
      /stdlib/python3.9/config-* && \
    find /stdlib/python3.9 -type d \( -name '__pycache__' -o -name 'test' -o -name 'tests' \) -exec rm -rf {} + && \
    find /stdlib/python3.9 -type l -delete && \
    find /stdlib/python3.9 -type f \( -name '*.pyc' -o -name '*.pyo' -o -name '*.so*' -o -name '*.a' -o -name '*.exe' -o -name '*.whl' \) -delete && \
    test -f /stdlib/python3.9/json/__init__.py && \
    test -f /stdlib/python3.9/threading.py && \
    test -f /stdlib/python3.9/tempfile.py && \
    test -f /stdlib/python3.9/LICENSE.txt && \
    install -D -m 0644 /stdlib/python3.9/LICENSE.txt /rootfs/usr/share/licenses/python3.9/LICENSE.txt

# ------------------------------------------------------------------------------
# Stage 1: Native Source Builder (Debian 12 Bookworm / glibc 2.36 / Clang 19)
# Pruned completely by BuildKit when building `--target *-prebuilt`.
# ------------------------------------------------------------------------------
FROM debian-base AS builder

ARG TARGETARCH
ARG BLOOD_CPU

SHELL ["/bin/bash", "-euo", "pipefail", "-c"]

RUN --mount=type=cache,id=apt-cache-${TARGETARCH},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=apt-lists-${TARGETARCH},target=/var/lib/apt/lists,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean && \
    DEBIAN_FRONTEND=noninteractive apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      binutils \
      ca-certificates \
      clang-19 \
      curl \
      libc6-dev \
      lld-19 \
      llvm-19 && \
    ln -sf /usr/bin/clang-19 /usr/local/bin/clang && \
    ln -sf /usr/bin/ld.lld-19 /usr/local/bin/ld.lld && \
    ln -sf /usr/bin/llvm-strip-19 /usr/local/bin/llvm-strip

ENV BLOOD_CC=clang-19 \
    BLOOD_CPU=${BLOOD_CPU} \
    BLOOD_DIRECT_LD=0 \
    BLOOD_NO_RELR=1 \
    BLOOD_OBJ_CACHE=0 \
    PATH="/opt/blood:${PATH}"

WORKDIR /src

# Reuse the single hardened Blood installer (pinned SHA-256 + tar-safety checks).
COPY scripts/blood-toolchain.env scripts/install-blood.sh ./scripts/
RUN bash ./scripts/install-blood.sh --fresh /opt/blood

COPY package.blood ./
COPY examples/embed_demo.blood ./examples/embed_demo.blood
COPY src/ ./src/

RUN mkdir -p /out && \
    BLOOD_DB=/tmp/blood-db blood build pythonplon.cli.main -o /out/pythonplon && \
    llvm-strip --strip-unneeded /out/pythonplon && \
    chmod 0755 /out/pythonplon && \
    # Fail-closed ABI parity gates: no DT_RELR, no GLIBC_PRIVATE, GLIBC <= 2.36, GCC <= 12.0.0, minimal DT_NEEDED
    elf_dyn="$(LC_ALL=C readelf -d /out/pythonplon)" && \
    elf_ver="$(LC_ALL=C readelf -V /out/pythonplon)" && \
    ! grep -qE '\((RELR|RELRSZ|RELRENT)\)' <<< "${elf_dyn}" && \
    ! grep -q 'GLIBC_ABI_DT_RELR' <<< "${elf_ver}" && \
    ! grep -q 'GLIBC_PRIVATE' <<< "${elf_ver}" && \
    max_glibc="$(grep -oE 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' <<< "${elf_ver}" | sed 's/GLIBC_//' | sort -V | tail -n 1 || true)" && \
    test -n "${max_glibc}" && \
    test "$(printf '2.36\n%s\n' "${max_glibc}" | sort -V | tail -n 1)" = "2.36" && \
    max_gcc="$(grep -oE 'GCC_[0-9]+\.[0-9]+(\.[0-9]+)?' <<< "${elf_ver}" | sed 's/GCC_//' | sort -V | tail -n 1 || true)" && \
    if [[ -n "${max_gcc}" ]]; then test "$(printf '12.0.0\n%s\n' "${max_gcc}" | sort -V | tail -n 1)" = "12.0.0"; fi && \
    needed="$(awk -F'[][]' '/\(NEEDED\)/ {print $2}' <<< "${elf_dyn}")" && \
    grep -qx 'libc\.so\.6' <<< "${needed}" && \
    bad_libs="$(grep -vE '^(libc\.so\.6|libm\.so\.6|libpthread\.so\.0|libdl\.so\.2|librt\.so\.1|libgcc_s\.so\.1|ld-linux-(x86-64|aarch64)\.so\.[12])$' <<< "${needed}" || true)" && \
    test -z "${bad_libs}" && \
    /out/pythonplon --version

# ------------------------------------------------------------------------------
# Shared Runtime Bases (Deduplicated across prebuilt and source-built targets)
# ------------------------------------------------------------------------------
FROM distroless-base-img AS distroless-base

LABEL org.opencontainers.image.title="pythonplon" \
      org.opencontainers.image.description="Minimal compiled Python 3.9 interpreter written in Blood" \
      org.opencontainers.image.url="https://github.com/periplon/pythonplon" \
      org.opencontainers.image.source="https://github.com/periplon/pythonplon" \
      org.opencontainers.image.vendor="periplon"

COPY --from=py39-stdlib /stdlib/python3.9 /usr/local/lib/python3.9
# Copies non-empty /rootfs into / so /work (65532:65532) and /usr/share/licenses/python3.9/LICENSE.txt
# preserve exact ownership across BuildKit, Docker, Podman, Buildah, and Kaniko.
COPY --from=py39-stdlib /rootfs /

ENV TMPDIR=/tmp \
    PYTHONPLON_STDLIB=/usr/local/lib/python3.9
WORKDIR /work
USER 65532:65532
HEALTHCHECK NONE

ENTRYPOINT ["/usr/local/bin/pythonplon"]
CMD ["--version"]

FROM debian-base AS slim-base

RUN DEBIAN_FRONTEND=noninteractive apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      ca-certificates \
      sqlite3 && \
    rm -rf /var/lib/apt/lists/* && \
    # Strip all SUID/SGID root binaries to harden non-root execution surface
    find / -xdev -perm /6000 -type f -exec chmod a-s {} + && \
    groupadd -g 65532 nonroot && \
    useradd -u 65532 -g 65532 -d /work -M -s /usr/sbin/nologin nonroot && \
    mkdir -m 0755 -p /work && chown 65532:65532 /work

LABEL org.opencontainers.image.title="pythonplon" \
      org.opencontainers.image.description="Compiled Python 3.9 interpreter written in Blood (Debian Bookworm slim variant with /bin/sh and sqlite3)" \
      org.opencontainers.image.url="https://github.com/periplon/pythonplon" \
      org.opencontainers.image.source="https://github.com/periplon/pythonplon" \
      org.opencontainers.image.vendor="periplon"

COPY --from=py39-stdlib /stdlib/python3.9 /usr/local/lib/python3.9
COPY --from=py39-stdlib /rootfs/usr/share/licenses/python3.9/LICENSE.txt /usr/share/licenses/python3.9/LICENSE.txt

ENV TMPDIR=/tmp \
    PYTHONPLON_STDLIB=/usr/local/lib/python3.9
WORKDIR /work
USER 65532:65532
HEALTHCHECK NONE

ENTRYPOINT ["/usr/local/bin/pythonplon"]
CMD ["--version"]

# ------------------------------------------------------------------------------
# Final Targets: Prebuilt CI Fast-Path & Source-Built Local Developer Path
# ------------------------------------------------------------------------------
FROM distroless-base AS runtime-prebuilt
ARG TARGETARCH
ARG VERSION
ARG VCS_REF
ARG BUILD_DATE
LABEL org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}"
COPY --from=bin --chmod=0755 /pythonplon-linux-${TARGETARCH} /usr/local/bin/pythonplon

FROM slim-base AS runtime-slim-prebuilt
ARG TARGETARCH
ARG VERSION
ARG VCS_REF
ARG BUILD_DATE
LABEL org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}"
COPY --from=bin --chmod=0755 /pythonplon-linux-${TARGETARCH} /usr/local/bin/pythonplon

FROM slim-base AS runtime-slim
ARG VERSION
ARG VCS_REF
ARG BUILD_DATE
LABEL org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}"
COPY --from=builder --chmod=0755 /out/pythonplon /usr/local/bin/pythonplon

# Default final stage (`docker build -t pythonplon .`)
FROM distroless-base AS runtime
ARG VERSION
ARG VCS_REF
ARG BUILD_DATE
LABEL org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}"
COPY --from=builder --chmod=0755 /out/pythonplon /usr/local/bin/pythonplon
