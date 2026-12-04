#!/bin/sh
# Print one decompiled function from the annotated dump: fn.sh annot.c 2005b0fc
awk -v f="$2" '$0 ~ "^// ==== .* @ "f"$" {p=1} p{print} p && /^}/{exit}' "$1"
