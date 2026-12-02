#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
[[ $(uname -s) == Darwin ]] || { echo 'Chỉ dành cho macOS'; exit 1; }
[[ ( -x "$ROOT/backend/.venv/bin/python" || -x "$ROOT/.venv/bin/python" ) && -f "$ROOT/frontend/dist/index.html" ]] || { echo 'Thiếu Python hoặc frontend/dist. Hãy chạy npm run build trước.'; exit 1; }
CONFIG="$ROOT/macos991/database-path.local"
if [[ $# -gt 1 ]]; then echo 'Chỉ cung cấp một đường dẫn CSDL'; exit 1; fi
if [[ $# -eq 1 ]]; then
    [[ "$1" = /* && -f "$1" ]] || { echo 'CSDL phải tồn tại và có đường dẫn tuyệt đối'; exit 1; }
    (umask 077; printf '%s\n' "$1" > "$CONFIG.tmp"; mv "$CONFIG.tmp" "$CONFIG")
fi
[[ -f "$CONFIG" ]] || { echo 'Hãy chạy lại với đường dẫn CSDL hiện tại làm tham số.'; exit 1; }
DB=$(cat "$CONFIG")
[[ "$DB" = /* && -f "$DB" ]] || { echo 'Không tìm thấy CSDL đã cấu hình'; exit 1; }
APP="$ROOT/Xếp TKB THPT Alpha.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
printf '%s' "$ROOT" > "$APP/Contents/Resources/project-path"
cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleExecutable</key><string>StartTKB</string><key>CFBundleIdentifier</key><string>vn.xeptkb.thpt.alpha1</string><key>CFBundleName</key><string>Xếp TKB THPT</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>1.0.0</string><key>CFBundleVersion</key><string>1.0.0</string><key>CFBundleIconFile</key><string>AppIcon</string><key>LSUIElement</key><true/></dict></plist>
EOF
cp "$ROOT/macos991/StartTKB" "$APP/Contents/MacOS/StartTKB"
cp "$ROOT/macos991/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
chmod +x "$APP/Contents/MacOS/StartTKB"
/usr/bin/plutil -lint "$APP/Contents/Info.plist"
echo "Đã tạo $APP"

STOP="$ROOT/Dừng TKB THPT Alpha.app"
mkdir -p "$STOP/Contents/MacOS" "$STOP/Contents/Resources"
cp "$APP/Contents/Resources/"* "$STOP/Contents/Resources/"
cp "$APP/Contents/Info.plist" "$STOP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleIdentifier vn.xeptkb.thpt.alpha1.stop' "$STOP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleName Dừng TKB THPT' "$STOP/Contents/Info.plist"
{ echo '#!/bin/bash'; echo 'export TKB_ACTION=stop'; tail -n +2 "$ROOT/macos991/StartTKB"; } > "$STOP/Contents/MacOS/StartTKB"
chmod +x "$STOP/Contents/MacOS/StartTKB"
/usr/bin/plutil -lint "$STOP/Contents/Info.plist"
echo "Đã tạo $STOP"
