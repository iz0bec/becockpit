#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Copia in secrets.h il token del Raspberry, senza mostrarlo. Wi-Fi e password restano come sono.
#   ./aggiorna-token.sh [utente@raspberry]
set -euo pipefail
file="${FILE:-$(cd "$(dirname "$0")" && pwd)/becockpit_s3/secrets.h}"
token=$(ssh "${1:-becockpit.local}" "sed -n 's/.*\"device_token\": \"\([0-9a-f]*\)\".*/\1/p' becockpit/software/data/config.json")
[[ "$token" =~ ^[0-9a-f]{48}$ ]] || { echo "Token non trovato sul Raspberry"; exit 1; }
grep -q '^#define DEVICE_TOKEN' "$file" || { echo "In secrets.h manca la riga DEVICE_TOKEN"; exit 1; }
sed -i.tmp "s/^#define DEVICE_TOKEN.*/#define DEVICE_TOKEN  \"$token\"/" "$file"
rm -f "$file.tmp"
echo "Token aggiornato. Ora ricompilare e caricare il firmware."
