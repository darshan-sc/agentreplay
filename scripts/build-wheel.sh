#!/bin/sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
package_bin="$repo_root/python/agentreplay/bin"
python_cmd=${PYTHON:-python3}
python_cmd=$(command -v "$python_cmd")
case "$python_cmd" in
  /*) ;;
  *) python_cmd=$(CDPATH= cd -- "$(dirname -- "$python_cmd")" && pwd)/$(basename -- "$python_cmd") ;;
esac

cleanup() {
  rm -rf "$package_bin"
}
trap cleanup EXIT

rm -rf "$repo_root/python/dist"
mkdir -p "$package_bin"
goos=${GOOS:-$(go env GOOS)}
goarch=${GOARCH:-$(go env GOARCH)}
binary_name=agentreplay
if [ "$goos" = "windows" ]; then
  binary_name=agentreplay.exe
fi

case "$goos/$goarch" in
  darwin/arm64) wheel_platform=macosx_11_0_arm64 ;;
  darwin/amd64) wheel_platform=macosx_10_9_x86_64 ;;
  linux/amd64) wheel_platform=manylinux_2_17_x86_64 ;;
  linux/arm64) wheel_platform=manylinux_2_17_aarch64 ;;
  windows/amd64) wheel_platform=win_amd64 ;;
  windows/arm64) wheel_platform=win_arm64 ;;
  *) echo "unsupported wheel target: $goos/$goarch" >&2; exit 1 ;;
esac

(
  cd "$repo_root"
  CGO_ENABLED=0 GOOS=$goos GOARCH=$goarch \
    go build -trimpath -ldflags="-s -w" -o "$package_bin/$binary_name" ./cmd/agentreplay
)
chmod +x "$package_bin/$binary_name"

(
  cd "$repo_root/python"
  AGENTREPLAY_WHEEL_PLATFORM=$wheel_platform "$python_cmd" -m build --wheel
)
