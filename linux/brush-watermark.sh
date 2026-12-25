#!/bin/bash
# Starts Brush Watermark from this checkout. install.sh links it as ~/.local/bin/brush-watermark.
# Lightroom under Wine starts it through lightroom-export-action.exe, so Wine's own settings have to go first:
# its libraries and Qt options are not for this program.
for v in $(compgen -e); do
  case $v in LD_LIBRARY_PATH|LD_PRELOAD|QT_*|QML*|PYTHON*|WINE*|DXVK*|VKD3D*|VK_*|GST_*|__GL*|FONTCONFIG*) unset "$v" ;; esac
done
app=$(dirname "$(dirname "$(readlink -f "$0")")")
log=${XDG_CACHE_HOME:-$HOME/.cache}/brush-watermark.log
mkdir -p "$(dirname "$log")"
cd "$HOME" || exit 1
exec "$app/.venv/bin/python" "$app/brush_watermark.py" "$@" >"$log" 2>&1
