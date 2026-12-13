#!/bin/bash
# Check the cross-linked library and emit a separate, signed input for review.
set -euo pipefail
source_file=${1:?supply the linked library}
out=${2:?supply the output directory}
deveco=${DEVECO_HOME:-/Applications/DevEco-Studio.app/Contents}
sdk=$deveco/sdk/default/openharmony
tools=$sdk/native/llvm/bin
java="$deveco/jbr/Contents/Home/bin/java"
signer=$sdk/toolchains/lib/binary-sign-tool.jar
"$tools/llvm-readelf" -hd "$source_file" > "$out/libnode.elf"
grep -q AArch64 "$out/libnode.elf"
grep -q '(SONAME).*\[libnode.so\]' "$out/libnode.elf"
[[ $(grep '(NEEDED)' "$out/libnode.elf" | grep -vcE '\[(libc\+\+_shared|libc)\.so\]' || true) == 0 ]]
"$tools/llvm-nm" -D --defined-only "$source_file" > "$out/libnode.exports"
for entry in _ZN4node5StartEiPPc napi_get_version napi_create_function; do
  grep -q " $entry$" "$out/libnode.exports"
done
"$tools/llvm-strip" --strip-all -o "$out/libnode.unsigned.so" "$source_file"
"$java" -jar "$signer" sign -inFile "$out/libnode.unsigned.so" -outFile "$out/libnode.so" -selfSign 1
"$java" -jar "$signer" display-sign -inFile "$out/libnode.so"
shasum -a 256 "$out/libnode.so"
