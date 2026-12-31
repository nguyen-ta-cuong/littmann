#!/bin/sh
# One part of the tests of a package, as files for `blood test`: tests/ci/part.sh core/engine 1 4
# The largest file goes first, each to the part with the least so far, so a new file needs no change here.
set -eu
# With a CDPATH, `cd` prints where it went, and that is no file.
CDPATH='' cd "$(dirname "$0")/../.."
[ $# -eq 3 ] || { echo "usage: tests/ci/part.sh PACKAGE PART PARTS" >&2; exit 2; }
# Without a file, a job would test nothing, or everything, and be green.
ls "$1"/*_tests.blood > /dev/null 2>&1 || { echo "tests/ci/part.sh: there are no tests in $1" >&2; exit 2; }
wc -c "$1"/*_tests.blood | awk '$2 != "total" { print $1, $2 }' | LC_ALL=C sort -k1,1nr -k2 | awk -v part="$2" -v parts="$3" '
    { to = 1; for (i = 2; i <= parts; i++) if (sum[i] + 0 < sum[to] + 0) to = i; sum[to] += $1; if (to == part) print $2 }'
