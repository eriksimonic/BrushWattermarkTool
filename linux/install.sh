#!/bin/bash
# Sets up Brush Watermark on Linux from this checkout, for your user only:
#   linux/install.sh                      program, ~/.local/bin/brush-watermark and a menu entry
#   linux/install.sh --lightroom PREFIX   also the "Brush Watermark" export action for Lightroom Classic in a Wine prefix
set -euo pipefail
app=$(dirname "$(dirname "$(readlink -f "$0")")")
prefix=
[ "${1:-}" = --lightroom ] && { prefix=${2:?the Wine prefix is missing}; prefix=$(readlink -f "$prefix"); }

[ -x "$app/.venv/bin/python" ] || python3 -m venv "$app/.venv"
"$app/.venv/bin/python" -c 'import PySide6, PIL, onnxruntime' 2>/dev/null ||
  "$app/.venv/bin/pip" install PySide6_Essentials Pillow onnxruntime  # requirements.txt, without the unused Qt add-ons

mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/256x256/apps
ln -sfn "$app/linux/brush-watermark.sh" ~/.local/bin/brush-watermark
"$app/.venv/bin/python" - "$app/brush_watermark/assets/icon.png" ~/.local/share/icons/hicolor/256x256/apps/brush-watermark.png <<'P'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA"); im.thumbnail((256, 256))
sq = Image.new("RGBA", (256, 256)); sq.paste(im, ((256 - im.width) // 2, (256 - im.height) // 2)); sq.save(sys.argv[2])
P
cat > ~/.local/share/applications/brush-watermark.desktop <<D
[Desktop Entry]
Type=Application
Name=Brush Watermark
Comment=Paint text watermarks onto JPG photos
Exec="$HOME/.local/bin/brush-watermark" %F
Icon=brush-watermark
Categories=Graphics;Photography;
MimeType=image/jpeg;
StartupWMClass=brush-watermark
D
update-desktop-database -q ~/.local/share/applications 2>/dev/null || true
echo "Installed: brush-watermark (also in the applications menu)"

if [ -n "$prefix" ]; then
  n=0
  for lr in "$prefix"/drive_c/users/*/AppData/Roaming/Adobe/Lightroom; do
    [ -d "$lr" ] || continue
    mkdir -p "$lr/Export Actions"
    cp "$app/linux/lightroom-export-action.exe" "$lr/Export Actions/Brush Watermark.exe"
    echo "Lightroom: Export > Post-Processing > After Export > Brush Watermark (after a restart of Lightroom)"
    n=1
  done
  [ $n = 1 ] || { echo "No Lightroom settings folder in $prefix. Start Lightroom once, then run this again." >&2; exit 1; }
fi
