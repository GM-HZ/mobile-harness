#!/bin/bash
# Build a candidate Host input from the locked Node source. Never replace the active inputs here.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../.." && pwd)
checkout=$root/vendor/repos/node
revision=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["submodules"]["node"])' "$root/versions.lock.json")
[[ $(git -C "$checkout" rev-parse HEAD) == "$revision" ]] || { echo "Node source pin mismatch" >&2; exit 1; }
deveco=${DEVECO_HOME:-/Applications/DevEco-Studio.app/Contents}
sdk=$deveco/sdk/default/openharmony/native
llvm=/opt/homebrew/opt/llvm@20
work=$root/.build/node24/$(printf '%s\n' "$revision" "$(shasum -a 256 "$here/"* | shasum -a 256 | cut -d' ' -f1)" | shasum -a 256 | cut -d' ' -f1)
mkdir -p "$work/tools" "$work/resources"
cd "$work"
if [[ ! -d node ]]; then
  temp=$(mktemp -d ./src.XXXXXX)
  git -C "$checkout" archive "$revision" | tar -xf - -C "$temp"
  (cd "$temp" && patch -p1 --batch --forward -i "$here/openharmony.diff")
  mv "$temp" node
fi
# LLVM 20 frontend and builtin headers, SDK runtime and OHOS libc++ (__n1 ABI).
ln -sfn "$("$llvm/bin/clang" -print-resource-dir)/include" resources/include
ln -sfn "$sdk/llvm/lib/clang/15.0.4/lib" resources/lib
export MH_NODE_HOST_OS=mac LC_ALL=C
export AR="$sdk/llvm/bin/llvm-ar" AR_host="$work/tools/mac-ar"
export CC="$work/tools/clang" CXX="$work/tools/clang++"
export CC_target="$CC" CXX_target="$CXX" LINK_target="$CXX" AR_target="$AR"
export CC_host=/usr/bin/clang CXX_host="$work/tools/mac++" LINK_host="$work/tools/mac++"
export LDFLAGS_host="" LDFLAGS="-Wl,--no-undefined"
for tool in clang clang++; do
  flags=()
  if [[ $tool == clang++ ]]; then
    flags=(-nostdinc++ -isystem "$sdk/llvm/include/libcxx-ohos/include/c++/v1" -stdlib=libc++ "-L$sdk/llvm/lib/aarch64-linux-ohos")
  fi
  {
    printf '#!/bin/bash\nexec '
    printf '%q ' "$llvm/bin/$tool" --target=aarch64-linux-ohos "--sysroot=$sdk/sysroot" \
      "--ld-path=$sdk/llvm/bin/ld.lld" "-resource-dir=$work/resources" -Qunused-arguments \
      -fPIC -fno-emulated-tls -D__OHOS__=1 -D__MUSL__=1 -D_LIBCPP_ENABLE_EXPERIMENTAL ${flags[@]+"${flags[@]}"}
    printf '"$@"\n'
  } >"tools/$tool"
done
cat >"$AR_host" <<'WRAPPER'
#!/bin/bash
# Apple ld needs normal archives, not thin archives.
flags=${1//T/}
shift
exec "$AR" "$flags" "$@"
WRAPPER
cat >"$CXX_host" <<'WRAPPER'
#!/bin/bash
args=()
link=true
for arg in "$@"; do
  case "$arg" in
    -Wl,--start-group|-Wl,--end-group) continue ;;
    -c|-E|-S) link=false ;;
  esac
  args+=("$arg")
done
if $link; then args+=(-framework CoreFoundation); fi
exec /usr/bin/clang++ "${args[@]}" -frtti
WRAPPER
chmod +x tools/*
cd node
python3 configure.py --dest-os=openharmony --dest-cpu=arm64 --cross-compiling --shared \
  --use_clang --with-intl=full-icu --without-node-snapshot --without-node-code-cache --without-npm --without-corepack
gmake -C out AR.host="$AR_host" -j"${JOBS:-6}" BUILDTYPE=Release libnode
bash "$here/sign.sh" "$work/node/out/Release/libnode.so" "$work"
