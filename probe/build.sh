#!/bin/bash
# build.sh: the probe as a windows library, from this mac, with what homebrew's llvm already holds
set -e
cd "$(dirname "$0")"
L=/opt/homebrew/opt/llvm/bin
python3 gen.py
$L/llvm-dlltool -m i386:x86-64 -d kernel32.def -l kernel32.lib
$L/clang --target=x86_64-pc-windows-msvc -Os -ffreestanding -fno-builtin -fno-stack-protector -mno-stack-arg-probe -nostdlib -Wall -Wno-unused-parameter -Wno-unused-variable -c probe.c -o probe.obj
lld-link /dll /noentry /nodefaultlib /opt:ref /opt:icf /def:probe.def /out:softspace_probe.dll probe.obj kernel32.lib
ls -l softspace_probe.dll | awk '{print $5 " bytes"}'
shasum -a 256 softspace_probe.dll | cut -c1-64
