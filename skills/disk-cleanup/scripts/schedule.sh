#!/usr/bin/env bash
# Install, remove or show the periodic disk cleanup on macOS (launchd) or Linux (crontab).
#
# Usage: schedule.sh install [--every-hours 6] [-- cleanup options...]
#        schedule.sh uninstall | status
#
# install copies cleanup.sh to ~/.local/share/disk-cleanup so the schedule survives skill updates;
# rerun install after updating the skill. Cleanup options, such as --root DIR, are passed through.
# Logs go to ~/Library/Logs/disk-cleanup.log (macOS) or ~/.local/state/disk-cleanup.log (Linux).

set -euo pipefail

ACTION=${1:-status}; shift || true
EVERY_HOURS=6
while [ $# -gt 0 ]; do
  case "$1" in
    --every-hours) EVERY_HOURS=$2; shift 2 ;;
    --) shift; break ;;
    *) echo "Unknown option: $1 (put cleanup options after --)" >&2; exit 2 ;;
  esac
done
EXTRA=("$@")

HERE=$(cd "$(dirname "$0")" && pwd)
DEST="$HOME/.local/share/disk-cleanup"
SCRIPT="$DEST/cleanup.sh"
LABEL=dev.skills.disk-cleanup
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

xml_escape() { sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'; }

case "$(uname -s)-$ACTION" in
  Darwin-install)
    mkdir -p "$DEST" "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
    cp "$HERE/cleanup.sh" "$SCRIPT"; chmod +x "$SCRIPT"
    args="    <string>/bin/bash</string>
    <string>$SCRIPT</string>"
    for a in ${EXTRA[@]+"${EXTRA[@]}"}; do args+="
    <string>$(printf '%s' "$a" | xml_escape)</string>"; done
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
$args
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:/Applications/Docker.app/Contents/Resources/bin</string>
  </dict>
  <key>StartInterval</key><integer>$((EVERY_HOURS * 3600))</integer>
  <key>LowPriorityIO</key><true/>
  <key>Nice</key><integer>10</integer>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/disk-cleanup.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/disk-cleanup.log</string>
</dict>
</plist>
EOF
    plutil -lint "$PLIST" >/dev/null
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$PLIST"
    echo "Installed: every $EVERY_HOURS h, log ~/Library/Logs/disk-cleanup.log"
    echo "Run now: launchctl kickstart gui/$(id -u)/$LABEL"
    ;;
  Darwin-uninstall)
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"; rm -rf "$DEST"
    echo "Removed"
    ;;
  Darwin-status)
    if launchctl print "gui/$(id -u)/$LABEL" 2>/dev/null | grep -E 'state|run interval|last exit'; then
      tail -5 "$HOME/Library/Logs/disk-cleanup.log" 2>/dev/null || true
    else echo "Not installed"; fi
    ;;
  Linux-install)
    mkdir -p "$DEST" "$HOME/.local/state"
    cp "$HERE/cleanup.sh" "$SCRIPT"; chmod +x "$SCRIPT"
    quoted=$(printf ' %q' ${EXTRA[@]+"${EXTRA[@]}"})
    line="0 */$EVERY_HOURS * * * nice -n 10 $SCRIPT$quoted >> $HOME/.local/state/disk-cleanup.log 2>&1 # $LABEL"
    { crontab -l 2>/dev/null | grep -v "# $LABEL" || true; echo "$line"; } | crontab -
    echo "Installed: every $EVERY_HOURS h, log ~/.local/state/disk-cleanup.log"
    ;;
  Linux-uninstall)
    { crontab -l 2>/dev/null | grep -v "# $LABEL" || true; } | crontab -
    rm -rf "$DEST"
    echo "Removed"
    ;;
  Linux-status)
    crontab -l 2>/dev/null | grep "# $LABEL" || echo "Not installed"
    tail -5 "$HOME/.local/state/disk-cleanup.log" 2>/dev/null || true
    ;;
  *)
    echo "Usage: schedule.sh install|uninstall|status (macOS or Linux; use schedule.ps1 on Windows)" >&2; exit 2 ;;
esac
