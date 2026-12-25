#!/bin/sh
# rofi等のランチャーから起動できるよう、デスクトップファイルを作成します。
# 使い方: sh tools/install-desktop.sh
set -eu
REPO="$(cd "$(dirname "$0")/.." && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS"
cat > "$APPS/bld-script-editor.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=BLD 台本エディタ
GenericName=Voice Drama Script Editor
Comment=BLD Project ボイスドラマ台本エディタ
Exec=python3 $REPO/tools/script_editor.py %f
Path=$REPO
Icon=$REPO/tools/bld-script-editor.svg
Terminal=false
Categories=Office;TextEditor;
Keywords=BLD;台本;ボイスドラマ;script;
MimeType=text/plain;
StartupWMClass=script_editor.py
DESKTOP
chmod +x "$APPS/bld-script-editor.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" || true
echo "作成しました: $APPS/bld-script-editor.desktop"
echo "rofi -show drun で「BLD」と検索してください。"
