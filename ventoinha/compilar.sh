#!/bin/bash
# Compila o driver nct6687 para o kernel atual (sem root). Repetir depois de cada atualizacao do kernel e rodar o instalar.sh.
set -euo pipefail; cd "$(dirname "$0")"
REPO=https://github.com/Fred78290/nct6687d; COMMIT=3e4861052c5d7931e66b6cb6a6484e733ff8a419
[ -d fonte/.git ] || git clone -q "$REPO" fonte
git -C fonte checkout -q "$COMMIT"; [ "$(git -C fonte rev-parse HEAD)" = "$COMMIT" ]
K=/lib/modules/$(uname -r)/build; L=; grep -qs CONFIG_CC_IS_CLANG=y "$K/.config" && L=LLVM=1
make -s -C "$K" M="$PWD/fonte" $L clean modules
cp fonte/nct6687.ko .; modinfo -F vermagic nct6687.ko
