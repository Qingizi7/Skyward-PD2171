#!/bin/bash
# Build Skyward recovery for vivo iQOO 9 (PD2171 / V2171A? — codename PD2171).
#
# Needs the toolchain upstream/rust-toolchain.toml names (installed by
# rustup), an Android NDK, and stock/recovery.img plus stock/adbd; see
# README.md. Point ANDROID_NDK_HOME at the NDK; r29 was used.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
: "${ANDROID_NDK_HOME:?set ANDROID_NDK_HOME to an Android NDK (r29 was used)}"
export ANDROID_NDK_ROOT="$ANDROID_NDK_HOME"
export PATH="$HOME/.cargo/bin:$PATH"

TOOLCHAIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64"
export CC_aarch64_linux_android="$TOOLCHAIN/bin/aarch64-linux-android30-clang"
export CXX_aarch64_linux_android="$TOOLCHAIN/bin/aarch64-linux-android30-clang++"
export AR_aarch64_linux_android="$TOOLCHAIN/bin/llvm-ar"
export RANLIB_aarch64_linux_android="$TOOLCHAIN/bin/llvm-ranlib"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$TOOLCHAIN/bin/aarch64-linux-android30-clang"

cd "$ROOT/upstream"

echo "== host: skyward-pack"
cargo build --release -p skyward-pack

echo "== android: skyward"
cargo build --release --target aarch64-linux-android -p skyward

echo "== android: skyward-system-init (static)"
RUSTFLAGS="-C target-feature=+crt-static" \
  cargo build --release --target aarch64-linux-android \
  -p skyward-system-init --target-dir target/system-init

# The phone's own typefaces: the recovery ramdisk shares the boot partition
# with a 52 MB kernel, and MiSansVF alone is 20 MB.
mkdir -p "$ROOT/build"
"$ROOT/upstream/target/release/skyward-pack" cat "$ROOT/stock/recovery.img" \
  recovery_resources/fonts/HYQiHei-EZS.ttf > "$ROOT/build/HYQiHei-EZS.ttf"
"$ROOT/upstream/target/release/skyward-pack" cat "$ROOT/stock/recovery.img" \
  recovery_resources/fonts/DroidSansMono.ttf > "$ROOT/build/DroidSansMono.ttf"

echo "== pack: skyward-pd2171.img"
mkdir -p "$ROOT/out"
# The stock ramdisk is 48.5 MB of a 96 MB partition; what Skyward does not
# use is dropped to make room: the WLAN driver (loaded from the vendor
# partition instead), and the two download tools.
target/release/skyward-pack recovery \
  --stock "$ROOT/stock/recovery.img" \
  --binary target/aarch64-linux-android/release/skyward \
  --system-init target/system-init/aarch64-linux-android/release/system-init \
  --config "$ROOT/devices/pd2171.toml" \
  --font "$ROOT/build/HYQiHei-EZS.ttf" \
  --mono "$ROOT/build/DroidSansMono.ttf" \
  --libraries "$ROOT/libs" \
  --adbd "$ROOT/stock/adbd" \
  --drop vendor/lib/modules/qca_cld3_qca6490.ko \
  --drop system/bin/aria2c \
  --drop system/bin/wget \
  --out "$ROOT/out/skyward-pd2171.img"

ls -lh "$ROOT/out/skyward-pd2171.img"
sha256sum "$ROOT/out/skyward-pd2171.img"
