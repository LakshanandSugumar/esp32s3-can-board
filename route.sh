#!/bin/bash
# Autoroute esp32s3_can.dsn with Freerouting (headless) -> esp32s3_can.ses
# Usage: FREEROUTING_JAR=/path/to/freerouting.jar bash route.sh [max_passes]
# (default jar location: tools/freerouting.jar, not checked in;
#  download from https://github.com/freerouting/freerouting/releases)
cd "$(dirname "$0")" || exit 1
JAR="${FREEROUTING_JAR:-tools/freerouting.jar}"
[ -f "$JAR" ] || { echo "freerouting jar not found: $JAR (set FREEROUTING_JAR)"; exit 1; }
mkdir -p tmp
rm -f esp32s3_can.ses
timeout 900 java -Djava.awt.headless=true -jar "$JAR" \
    --gui.enabled=false -de esp32s3_can.dsn -do esp32s3_can.ses -mp "${1:-60}" \
    > tmp/freerouting.log 2>&1
rc=$?
echo "freerouting exit code: $rc"
grep -iE 'unrouted|incomplete|completed|error|exception' tmp/freerouting.log | tail -12
ls -la esp32s3_can.ses
