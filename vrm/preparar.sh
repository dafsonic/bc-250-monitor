#!/bin/bash
# Baixa o driver bc250_vrm (Hexxeh, GPL-2.0), que le os reguladores de tensao, em versao fixada. Sem root. Depois: sudo ./instalar.sh vrm
set -euo pipefail; cd "$(dirname "$0")"
COMMIT=67aea0d9416eec93ec058af3ff519e81af283950   # v1.1.0: sem fio nem solda
[ -d fonte ] && { echo 'driver ja baixado'; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
git clone -q https://github.com/Hexxeh/bc250-vrm-dkms "$T/r"; git -C "$T/r" checkout -q "$COMMIT"; [ "$(git -C "$T/r" rev-parse HEAD)" = "$COMMIT" ]
mkdir fonte; cp "$T"/r/{bc250_vrm_core.c,nct6687_smbus.c,nct6687_smbus.h,Makefile,LICENSE} fonte/
# o dkms.conf original so serve para kernel feito com clang; este serve para os dois
cat > fonte/dkms.conf <<'D'
PACKAGE_NAME="bc250-vrm"
PACKAGE_VERSION="1.1.0"
BUILT_MODULE_NAME[0]="bc250_vrm"
DEST_MODULE_LOCATION[0]="/kernel/drivers/hwmon"
AUTOINSTALL="yes"
L=""; grep -qs '^CONFIG_CC_IS_CLANG=y' "${kernel_source_dir}/.config" && L="LLVM=1"
MAKE[0]="make -C ${kernel_source_dir} M=${dkms_tree}/${PACKAGE_NAME}/${PACKAGE_VERSION}/build $L modules"
D
echo "driver $COMMIT"
