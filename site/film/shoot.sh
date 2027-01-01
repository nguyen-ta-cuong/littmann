#!/bin/zsh
# Films the real app for the website, in the background: site/film/shoot.sh STEP [TAKE ...]
#
#   prepare        builds everything below build/film: a copy of the app of its own, the tools, and the Mac of
#                  somebody who makes an app named Nimbus. Nothing in it is real
#   icons          puts the icon of the app into site/page/assets
#   data           has `littmann` measure both builds, for the app in the page, and writes how it starts: site/page/demo/data
#   take [TAKE …]  films takes, or all of them. A take is a script in shoot/takes
#   stills         photographs all tabs but Launch, dark and light, for whoever gets pictures instead of the app, and does `drawings`
#   drawings       draws the tab Launch and the App Store, and writes the launch for the app in the page. That opens no window, and
#                  takes nothing of the other steps
#   frames         makes pictures of the takes, 60 for each second, which the film is cut from (2 GB)
#   film           renders the film and the loops into site/page/media (two minutes, with eight browsers: FILM_WORKERS=4 on
#                  a Mac that has other work)
#
# After a change to the icon, the window or Nimbus, all of them in this order bring the website up to date.
#
# The copy has a bundle id of its own and never comes to the front, so nobody has to stop working. What is copied in a
# take stays in the copy. It takes Xcode, ImageMagick, ffmpeg, cwebp, Google Chrome, `puppeteer-core` (see render.mjs),
# and for the sound numpy and scipy:
#
#   python3 -m venv build/tools/python && build/tools/python/bin/pip install numpy scipy
#
# The first time, macOS asks whether the terminal may record the screen and use accessibility.
#
# If the project lies in Documents, Downloads or on the Desktop, film somewhere else: macOS asks before a copy that it has
# not seen may read there, and until somebody answers, no window opens. FILM_WORK=/tmp/film site/film/shoot.sh take
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$PWD; work=${FILM_WORK:-$root/build/film}; tools=$work/tools; home=$work/home
export PUPPET=$work/puppet.sock FILM_HOME=$home
store=(); [[ -n ${BLOOD_DB:-} ]] && store=(--db $BLOOD_DB)
derived=$home/Library/Developer/Xcode/DerivedData/Nimbus-fzqwhkxotbnevrdlaymcpgsuijok/Build/Intermediates.noindex/ArchiveIntermediates/Nimbus/IntermediateBuildFilesPath/Nimbus.build/Release-iphoneos/Nimbus.build/Nimbus-LinkMap-normal-arm64.txt
archives=$home/Library/Developer/Xcode/Archives
# The newest builds are of the day on which `prepare` ran.
latest=($archives/*/Nimbus.xcarchive(N))
app=$work/app/Littmann.app

pid() { pgrep -f "^(/private)?$app" | head -1 }
# Opens the copy without the focus, with the files after it, dark or as `look` says, whatever the Mac is: begin [FILE …]
begin() {
  local old=$(pid || true)
  if [[ -n $old ]]; then kill $old; sleep .6; fi
  rm -f $PUPPET
  open -g -n $app --env HOME=$home --env PUPPET=$PUPPET --env PUPPET_LOOK=${look:-Dark} --env DYLD_INSERT_LIBRARIES=$tools/puppet.dylib ${1:+--args} "$@"
  for i in {1..50}; do [[ -S $PUPPET ]] && break; sleep .1; done
  if [[ ! -S $PUPPET ]]; then
    kill -9 $(pid) 2> /dev/null || true
    print -u2 "$app opened no window. If macOS asks whether it may read a folder, set FILM_WORK to one outside of Documents, Downloads and Desktop."
    exit 1
  fi
  sleep 2.4
}

# The build that arrives in the take `archive` is not there yet, and the app has never seen it.
forget() {
  rm -rf $archives/*/*12.10.xcarchive(N) "$home/Library/Application Support/Littmann/builds/"*4125*(N)
  python3 -I - "$home/Library/Application Support/Littmann/"*.json(N) <<'PY'
import json, sys
for path in sys.argv[1:]:
    known = json.load(open(path))
    for name, rows in known.items():
        if isinstance(rows, list):
            known[name] = [r for r in rows if "12.10.xcarchive" not in json.dumps(r)]
    json.dump(known, open(path, "w"))
PY
}

# No window opens for what is made up from end to end.
drawings() {
  mkdir -p $tools $work/stills
  blood $store build bench.ui.main -o $tools/uibench
  $tools/uibench shots $work/stills dark store 88-store-versions-site
  cwebp -quiet -q 86 -m 6 -sharp_yuv $work/stills/dark-88-store-versions-site.png -o site/page/media/store.webp
  # Nobody has recorded this launch, which the app in the page shows as well. All the small squares take less room when nothing is lost.
  $tools/uibench launch site/page/demo/data/launch.json
  for look in dark light; do $tools/uibench shots $work/stills $look launch 121-launch-site; done
  for to from in launch dark-121-launch-site launch-light light-121-launch-site launch-clip dark-121-launch-site-clip; do
    cwebp -quiet -lossless -z 9 -m 6 $work/stills/$from.png -o site/page/media/$to.webp
  done
}

case ${1:-} in
prepare)
  mkdir -p $tools $work/sample $work/takes
  blood $store build bench.ui.main -o $tools/uibench
  $tools/uibench sample $work/sample
  BUNDLE_ID=dev.littmann.film sh apps/mac/bundle.sh $work/app
  /usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" $app/Contents/Info.plist
  # Without the hardened runtime, or it would not load the helper.
  codesign --force --sign - $app
  swiftc -O -swift-version 5 -suppress-warnings site/film/shoot/stage.swift -o $tools/stage
  swiftc -O site/film/shoot/icon.swift -o $tools/icon
  clang -dynamiclib -fobjc-arc -O2 -w -framework AppKit site/film/shoot/puppet.m -o $tools/puppet.dylib
  codesign --force --sign - $tools/puppet.dylib
  python3 -I site/film/shoot/make_home.py $work/sample $home
  $tools/icon $app $work/icon-1024.png 1024 ;;
icons)
  # The icon is the 824 points in the middle, and the rest is room for its shadow, which a page does not need. The dots
  # in its red turn dark when they get small, so the small ones are brighter. An iPhone cuts the corners itself.
  tight=(magick $work/icon-1024.png -crop 824x824+100+100 +repage)
  for s in 64 128; do $tight -modulate 125,110 -resize ${s}x$s -strip site/page/assets/icon-$s.png; done
  $tight -resize 180x180 -background '#0b090a' -flatten -strip site/page/assets/icon-180.png ;;
data)
  blood $store build littmann.main -o $tools/littmann
  mkdir -p $work/data
  cd $home/Developer
  $tools/littmann summary $latest --project nimbus-ios --linkmap $work/sample/Nimbus-LinkMap-normal-arm64.txt --save-snapshot $work/data/head.json --quiet > /dev/null
  $tools/littmann summary $archives/2026-12-18/*.xcarchive --project nimbus-ios --linkmap $work/home-work/old-LinkMap.txt --save-snapshot $work/data/base.json --quiet > /dev/null
  cp $work/data/{head.json,head.json.symbols,base.json} $root/site/page/demo/data/
  # The lines of what the tab "Code" lists.
  python3 -I - $work/data/head.json nimbus-ios > $root/site/page/demo/data/code.json <<'PY'
import json, sys
snapshot, root = sys.argv[1:]
paths = {p["path"] for d in json.load(open(snapshot))["dead_code"]["all"] for p in d["places"]}
print(json.dumps({p: open(f"{root}/{p}").read() for p in sorted(paths)}, indent=1))
PY
  # Nobody can start an app that does not exist, so how it starts is made up as well.
  $tools/uibench launch $root/site/page/demo/data/launch.json ;;
take)
  shift
  takes=("$@"); [[ $# -eq 0 ]] && takes=(open zoom finding trash code owners changes history symbols sides archive)
  forget
  for t in $takes; do
    case $t in
      open) # Somebody opens the app for the first time.
        rm -rf "$home/Library/Application Support/Littmann"; cp $work/sample/Nimbus-LinkMap-normal-arm64.txt $derived; begin ;;
      changes) # The app once saw 7.3.2 while its linker map was there, so it kept what it is made of.
        cp $work/sample/Nimbus-7.3.2-LinkMap-normal-arm64.txt $derived; begin $archives/2026-12-18/*.xcarchive
        cp $work/sample/Nimbus-LinkMap-normal-arm64.txt $derived; begin $latest ;;
      archive) # The app looks for new archives every two seconds. The next look comes just after the one in the take has arrived.
        # The first time it takes half a second to arrive, and would miss that look.
        sh site/film/shoot/arrive.sh; forget
        begin $latest; sleep 1.45 ;;
    esac
    $tools/stage $(pid) $work/takes/$t.mov site/film/shoot/takes/$t.txt
    if [[ $t == trash && ! -d $home/Developer/nimbus-ios/App/Assets.xcassets/sunrise-hero.imageset ]]; then
      print -u2 "Your Trash still has what this take moved there: sunrise-hero, onboarding-map and paywall-globe."
    elif [[ $t == code && ! -f $home/Developer/nimbus-ios/App/Weather/HourStrip.swift ]]; then
      print -u2 "Your Trash still has what this take moved there: HourStrip.swift."
    fi
  done
  kill $(pid) ;;
stills)
  mkdir -p $work/stills
  forget
  # In a new home, nobody has said yes to the project, the linker map and the older build. That one keeps a map of its own once
  # somebody has said yes to one.
  if ! grep -q '"project": *"' "$home/Library/Application Support/Littmann/recent.json" 2> /dev/null; then
    yes() { print "size 1240 780\nplace 640 790\nwait 1500\n$1" > $work/yes.txt; $tools/stage $(pid) - $work/yes.txt }
    cp $work/sample/Nimbus-LinkMap-normal-arm64.txt $derived; begin $latest; yes "click 252 276 200\nwait 2500\nclick 252 252 200\nwait 2500"
    cp $work/sample/Nimbus-7.3.2-LinkMap-normal-arm64.txt $derived; begin $archives/2026-12-18/*.xcarchive; sleep 3
    cp $work/sample/Nimbus-LinkMap-normal-arm64.txt $derived; begin $latest; yes "click 238 353 200\nwait 2500"
  fi
  for look in Dark Light; do
    begin $latest
    { print "size 1240 780\nplace 640 790\nwait 1500\nshot $work/stills/map-$look.png"
      for name at in changes 486 history 553 binaries 617 symbols 686 code 746; do
        print "click $at 26 200\nwait 500\nmove 640 790 100\nwait 1800\nshot $work/stills/$name-$look.png"
      done } > $work/stills.txt
    $tools/stage $(pid) - $work/stills.txt
  done
  kill $(pid)
  for name in map changes history binaries symbols code; do
    cwebp -quiet -q 86 -m 6 -sharp_yuv $work/stills/$name-Dark.png -o site/page/media/$name.webp &
    cwebp -quiet -q 86 -m 6 -sharp_yuv $work/stills/$name-Light.png -o site/page/media/$name-light.webp &
  done
  drawings
  wait ;;
drawings) drawings ;;
frames)
  # While a window is filmed, macOS puts a sign over its buttons. This is how they look without it.
  begin; $tools/stage $(pid) - =(print "size 1240 780\nplace 640 790\nwait 1500\nshot $work/window.png"); kill $(pid)
  magick $work/window.png -crop 170x104+0+0 +repage $work/buttons.png
  for t in $work/takes/*.mov; do
    name=${t:t:r}; rm -rf $work/frames/$name; mkdir -p $work/frames/$name
    ffmpeg -v error -y -i $t -i $work/buttons.png -filter_complex "[0:v]fps=60[v];[v][1:v]overlay=0:0" -q:v 2 $work/frames/$name/%05d.jpg &
  done
  wait ;;
film)
  media=site/page/media; url=http://localhost:4398
  node site/serve.mjs site/film site/page build/site $work --port 4398 > /dev/null & server=$!
  trap "kill $server" EXIT
  sleep .5
  node site/film/sounds.mjs $work/takes > $work/sounds.json
  python=build/tools/python/bin/python3; [[ -x $python ]] || python=python3
  $python site/film/score.py $work/sounds.json $work/score.wav
  node site/film/render.mjs $url/film.html all $work/silent.mp4 ${FILM_WORKERS:-8}
  # Loud enough for a phone, with nothing cut off.
  said=$(ffmpeg -hide_banner -i $work/score.wav -af loudnorm=I=-15:TP=-1.5:LRA=9:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
  of() { print -r -- $said | sed -nE "s/.*\"$1\" : \"([^\"]+)\".*/\1/p" }
  ffmpeg -v error -y -i $work/silent.mp4 -i $work/score.wav -map 0:v -map 1:a -c:v libx264 -preset slow -crf 24 -profile:v high -pix_fmt yuv420p -g 120 -bf 3 -tune animation -movflags +faststart -c:a aac -b:a 192k -ar 48000 \
    -af "loudnorm=I=-15:TP=-1.5:LRA=9:measured_I=$(of input_i):measured_TP=$(of input_tp):measured_LRA=$(of input_lra):measured_thresh=$(of input_thresh):offset=$(of target_offset):linear=true" -shortest $media/film.mp4
  # Cloudflare takes no file of more than 25 MiB.
  (( $(stat -f %z $media/film.mp4) <= 25 << 20 )) || { print -u2 "$media/film.mp4 is too large for Cloudflare. Raise -crf by one"; exit 1 }
  # Git has the sum of the film and not the film. By that, site/build.mjs and site/publish.sh know which one is the right one.
  python3 -I - $media/film.json $(shasum -a 256 $media/film.mp4 | cut -d' ' -f1) <<'PY'
import json, sys
path, digest = sys.argv[1:]
about = json.load(open(path, encoding="utf-8"))
about["sha256"] = digest
with open(path, "w", encoding="utf-8") as f:
    f.write(json.dumps(about, indent=2, ensure_ascii=False) + "\n")
PY
  for name in changes archive; do
    node site/film/render.mjs "$url/clip.html?name=$name" all $work/$name.mp4 2
    ffmpeg -v error -y -i $work/$name.mp4 -an -c:v libx264 -preset slow -crf 24 -profile:v high -pix_fmt yuv420p -tune animation -movflags +faststart $media/$name.mp4
  done
  # What stands there until a loop plays.
  ffmpeg -v error -y -ss 4.6 -i $media/changes.mp4 -frames:v 1 $work/changes.png
  ffmpeg -v error -y -ss 3.4 -i $media/archive.mp4 -frames:v 1 $work/archive.png
  cwebp -quiet -q 86 -m 6 $work/changes.png -o $media/changes-clip.webp
  cwebp -quiet -q 86 -m 6 $work/archive.png -o $media/archive.webp
  node site/film/render.mjs $url/film.html still $work/posters 5.15
  magick $work/posters/05.15.jpg -quality 84 $media/film.jpg
  magick $work/posters/05.15.jpg -resize 1200x675 -gravity center -crop 1200x630+0+0 +repage -quality 88 site/page/assets/card.jpg
  print "$media/film.mp4 is not in git. Until site/publish.sh has put it online, only this folder has it." ;;
*) awk 'NR > 1 { if (!/^#/) exit; sub(/^# ?/, ""); print }' "$0"; exit 2 ;;
esac
