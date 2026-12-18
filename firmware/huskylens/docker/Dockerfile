# Build environment for the firmware: Kendryte's Linux compiler (the same GCC 8.2.0
# that upstream pins for Windows) and the pinned source dependencies.
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      ca-certificates curl xz-utils git make cmake ninja-build gcc libc6-dev python3 python3-serial \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/tc.tar.xz https://github.com/kendryte/kendryte-gnu-toolchain/releases/download/v8.2.0-20190409/kendryte-toolchain-ubuntu-amd64-8.2.0-20190409.tar.xz \
    && echo "$(sha256sum /tmp/tc.tar.xz)" && mkdir -p /opt && tar -xJf /tmp/tc.tar.xz -C /opt && rm /tmp/tc.tar.xz
# Revisions from tools/bootstrap_deps.py
RUN set -e; get() { git init -q /deps/$1 && cd /deps/$1 && git remote add origin $2 && git fetch -q --depth 1 origin $3 && git checkout -q FETCH_HEAD; }; \
    get kendryte-standalone-sdk https://github.com/kendryte/kendryte-standalone-sdk 02576ba67e8797444f3ee3f34c625b5ed048e707; \
    get micropython https://github.com/micropython/micropython e0e9fbb17ed6fd06bb76e266ae554784c9c80804; \
    get littlefs https://github.com/littlefs-project/littlefs adad0fbbcf5382c20978d07f94f9c13be9041c1b
ENV KENDRYTE_SDK_DIR=/deps/kendryte-standalone-sdk \
    KENDRYTE_TOOLCHAIN_BIN=/opt/kendryte-toolchain/bin \
    HACKYLENS_MICROPYTHON_DIR=/deps/micropython \
    HACKYLENS_LITTLEFS_DIR=/deps/littlefs \
    LD_LIBRARY_PATH=/opt/kendryte-toolchain/bin \
    PATH=$PATH:/opt/kendryte-toolchain/bin
RUN git config --global --add safe.directory '*'
WORKDIR /huskylens-work
