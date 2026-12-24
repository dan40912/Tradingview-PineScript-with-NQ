#!/usr/bin/env bash
# 在 Linux 編 Windows 版並壓成 zip。需要：rustup target add x86_64-pc-windows-gnu、apt install gcc-mingw-w64-x86-64 zip
set -euo pipefail
cd "$(dirname "$0")"
T=x86_64-pc-windows-gnu; N="NQ Trade Desk"; D="dist/$N"
cargo build --release --target $T
mkdir -p "$D/data"; rm -f "$D/data/"*.csv.gz dist/NQTradeDesk-win-x64.zip
cp target/$T/release/NQTradeDesk.exe "$D/"
cp "$(find target/$T/release/build -path '*x64/WebView2Loader.dll' -print -quit)" "$D/"
cp ../data/*_1m_*.csv.gz "$D/data/"
(cd dist && zip -qr9 NQTradeDesk-win-x64.zip "$N")
ls -la dist/*.zip
