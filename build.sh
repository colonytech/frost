#!/bin/bash
# build.sh: softpoint as a windows library, from this mac. the law is printed by glean first, and is never edited after
set -e
cd "$(dirname "$0")"
L=/opt/homebrew/opt/llvm/bin
python3 tools/gen_point.py
cd native
for l in kernel32 user32 gdi32 opengl32; do $L/llvm-dlltool -m i386:x86-64 -d $l.def -l $l.lib; done
$L/clang --target=x86_64-pc-windows-msvc -O2 -ffreestanding -fno-builtin -fno-stack-protector -mno-stack-arg-probe -nostdlib -Wall -Wno-unused-parameter -Wno-unused-variable -Wno-unused-function -Wno-misleading-indentation -c softpoint.c -o softpoint.obj
lld-link /dll /noentry /nodefaultlib /opt:ref /def:softpoint.def /out:softpoint.dll softpoint.obj kernel32.lib user32.lib gdi32.lib opengl32.lib
$L/clang --target=x86_64-pc-windows-msvc -O1 -DTRACE -finstrument-functions -ffreestanding -fno-builtin -fno-stack-protector -mno-stack-arg-probe -nostdlib -w -c softpoint.c -o softpoint-trace.obj
lld-link /dll /noentry /nodefaultlib /def:softpoint.def /map:softpoint-trace.map /out:softpoint-trace.dll softpoint-trace.obj kernel32.lib user32.lib gdi32.lib opengl32.lib
ls -l softpoint.dll | awk '{print $5 " bytes"}'
