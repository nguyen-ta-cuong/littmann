#!/bin/sh
# Prints the license of Littmann, and the work of others that is in it with their licenses, as one text: licenses/all.sh. The app has
# it in Contents/Resources/Licenses.txt, and the website in /licenses.txt, because all of these licenses ask to be in every copy.
set -eu
cd "$(dirname "$0")/.."
for text in LICENSE NOTICE THIRD-PARTY-NOTICES.md licenses/blood/LICENSE licenses/blood/THIRD-PARTY-NOTICES.md licenses/blood/UNICODE-LICENSE.txt site/page/fonts/OFL.txt; do
    printf '%s\n%s\n%s\n\n' "================================================================================" "$text" "================================================================================"
    cat "$text"
    echo
done
