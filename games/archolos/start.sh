#!/bin/bash
# Starts Archolos. Steam must be running.
#   start.sh             on the whole screen, so that you can take over and play at any time
#   start.sh --window    in a window
#   start.sh --hidden    on an invisible screen: the desktop is not used, and you watch on the page
set -euo pipefail
case "${1:-}" in
  "") SHOW=(-f) ;;
  --window) SHOW=(-W 1600 -H 900) ;;
  --hidden) SHOW=(--backend headless -W 1280 -H 720) ;;
  *) echo "unknown: $1"; exit 1 ;;
esac
S=~/.local/share/Steam; A=$S/steamapps; GAME=$A/common/TheChroniclesOfMyrtana/System
pgrep -x steam >/dev/null || { echo "Steam is not running"; exit 1; }
pactl list short sinks | grep -q backseat || pactl load-module module-null-sink sink_name=backseat sink_properties=device.description=backseat >/dev/null
# The page records only this output. In a window you hear it too, through a copy to your loudspeakers.
COPY=$(pactl list short modules | awk '/module-loopback/ && /source=backseat.monitor/ {print $1}')
if [ "${1:-}" = --hidden ]; then
  [ -z "$COPY" ] || pactl unload-module "$COPY"
else
  [ -n "$COPY" ] || pactl load-module module-loopback source=backseat.monitor latency_msec=30 >/dev/null
fi
grep -q "^useQuickSaveKeys=1" "$GAME/Gothic.ini" || echo "Set useQuickSaveKeys=1 in $GAME/Gothic.ini, or the player cannot save (F5) and load (F9)"
mkdir -p $A/compatdata/1467450
export STEAM_COMPAT_DATA_PATH=$A/compatdata/1467450 STEAM_COMPAT_CLIENT_INSTALL_PATH=$S
export STEAM_COMPAT_INSTALL_PATH=$A/common/TheChroniclesOfMyrtana STEAM_COMPAT_LIBRARY_PATHS=$A
export BACKSEAT=1      # only a game with this mark gets keys
export STEAM_COMPAT_APP_ID=1467450 SteamAppId=1467450 SteamGameId=1467450 PULSE_SINK=backseat PROTON_LOG=${PROTON_LOG:-0}
cd "$GAME"
exec gamescope "${SHOW[@]}" -w 1280 -h 720 -r 60 -- \
  "$A/common/SteamLinuxRuntime_4/_v2-entry-point" --verb=waitforexitandrun -- \
  "$A/common/Proton - Experimental/proton" waitforexitandrun "$GAME/Gothic2.exe" -game:TheChroniclesOfMyrtana.ini
