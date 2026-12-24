#!/usr/bin/env bash
# Check that a built OmniCortex APK carries the repository's project version.
#   bash tests/android/check_apk_version.sh path/to/omnicortex-X.Y.Z-...-debug.apk
# Compares the manifest's versionName (read with the Android SDK's aapt or aapt2, found under ANDROID_HOME,
# ANDROID_SDK_ROOT or buildozer's ~/.buildozer SDK) and the file name with the VERSION file.
set -uo pipefail

apk=${1:?usage: check_apk_version.sh APK}
root=$(cd -- "$(dirname -- "$0")/../.." && pwd -P)
want=$(tr -d '[:space:]' < "$root/VERSION")
[[ "$want" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "VERSION is not X.Y.Z: '$want'" >&2; exit 1; }
[ -f "$apk" ] || { echo "APK not found: $apk" >&2; exit 1; }

case "$(basename -- "$apk")" in
  omnicortex-"$want"-*.apk) ;;
  *) echo "APK file name does not carry version $want: $(basename -- "$apk")" >&2; exit 1 ;;
esac

tool=
for dir in "${ANDROID_HOME:-}" "${ANDROID_SDK_ROOT:-}" "$HOME/.buildozer/android/platform/android-sdk"; do
  [ -n "$dir" ] && [ -d "$dir/build-tools" ] || continue
  for name in aapt aapt2; do
    found=$(find "$dir/build-tools" -maxdepth 2 -type f -name "$name" -perm -u+x 2>/dev/null | LC_ALL=C sort -V | tail -n 1)
    if [ -n "$found" ]; then tool=$found; break 2; fi
  done
done
[ -n "$tool" ] || { echo "No aapt or aapt2 found in the Android SDK build-tools" >&2; exit 1; }

badging=$("$tool" dump badging "$apk" 2>/dev/null) || { echo "$tool could not read $apk" >&2; exit 1; }
got=$(printf '%s\n' "$badging" | sed -n "s/^package: .* versionName='\([^']*\)'.*/\1/p" | head -n 1)
if [ "$got" != "$want" ]; then
  echo "APK manifest versionName is '$got', expected '$want' (from VERSION)" >&2
  exit 1
fi
echo "APK $(basename -- "$apk"): versionName $got matches VERSION ($tool)"
