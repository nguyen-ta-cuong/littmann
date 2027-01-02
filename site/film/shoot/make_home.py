"""Makes a home folder for the Littmann app that shows a made-up developer's Mac: Xcode archives of
the weather app "Nimbus" over four months, two other apps, the project it comes from, and the LinkMap
of the last build. Nothing in it is real.

It takes ImageMagick and Xcode. What `bench.ui.main sample FOLDER` wrote is where it begins.

Usage: python3 -I make_home.py SAMPLE_FOLDER HOME
"""
import json
import math
import os
import plistlib
import shutil
import struct
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

# In full, because Xcode's notes about a project have its path in them.
sample, home = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
work = home.parent / "home-work"
KB, MB = 1024, 1024 * 1024

# name: bytes in the catalog of the app
IMAGES = {
    "storm-hero": 1_640_000, "sunrise-hero": 1_280_000, "snow-hero": 1_050_000, "onboarding-map": 860_000,
    "paywall-globe": 690_000, "radar-legend": 440_000, "widget-backdrop": 352_000, "cloud-texture": 283_000,
    "wind-arrows": 226_000, "moon-phases": 181_000, "pollen-chart": 145_000, "uv-gauge": 116_000,
    "rain-drops": 92_000, "city-lights": 74_000, "compass-rose": 59_000, "empty-places": 47_000,
    "share-card": 38_000, "premium-badge": 30_000, "tide-table": 24_000,
}
TINTS = {
    "storm-hero": ("#0b1726", "#6f8fb0"), "sunrise-hero": ("#3a1330", "#ffb36b"), "snow-hero": ("#6f86a3", "#f2f7ff"),
    "onboarding-map": ("#0e2b2b", "#7fd0b0"), "paywall-globe": ("#111a4a", "#6f7cff"),
}


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, **kw)


def picture(name, side):
    """A picture with enough detail that it takes room, like a photo of the sky."""
    out = work / "png" / f"{name}-{side}.png"
    if not out.exists():
        a, b = TINTS.get(name, ("#152033", "#8fb4d8"))
        w, h = side, max(8, round(side * 0.62))
        run("magick", "-seed", sum(map(ord, name)), "-size", f"{w}x{h}", f"plasma:{a}-{b}", "-attenuate", "0.22", "+noise", "Gaussian", "-depth", "8", "-strip", f"PNG24:{out}")
    return out


def catalog(folder, sizes, scale="3x"):
    """Writes an asset catalog with these pictures."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    info = {"author": "xcode", "version": 1}
    (folder / "Contents.json").write_text(json.dumps({"info": info}))
    for name, side in sizes.items():
        at = folder / f"{name}.imageset"
        at.mkdir()
        shutil.copy(picture(name, side), at / f"{name}@{scale}.png")
        images = [{"idiom": "universal", "scale": s} | ({"filename": f"{name}@{scale}.png"} if s == scale else {}) for s in ("1x", "2x", "3x")]
        (at / "Contents.json").write_text(json.dumps({"images": images, "info": info}, indent=2))


def compiled(folder, out, platform="iphoneos", least="17.0"):
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    r = subprocess.run(["xcrun", "actool", str(folder), "--compile", str(out), "--platform", platform, "--minimum-deployment-target", least, "--output-format", "human-readable-text"], capture_output=True, text=True)
    if not (out / "Assets.car").exists():
        sys.exit(f"actool: {r.stdout}{r.stderr}")
    return out / "Assets.car"


def disk_sizes(car):
    """Bytes of every picture in a compiled catalog."""
    rows = json.loads(run("xcrun", "assetutil", "--info", car).stdout)
    out = {}
    for r in rows:
        if r.get("AssetType") == "Image":
            out[r["Name"]] = out.get(r["Name"], 0) + r.get("SizeOnDisk", 0)
    return out


def encrypted(path):
    """Has the binary at `path` say what each one from the App Store says: that Apple has encrypted its code. Then nobody can tell which module is how large."""
    data = bytearray(path.read_bytes())
    count, size = struct.unpack_from("<II", data, 16)
    struct.pack_into("<II", data, 16, count + 1, size + 24)
    struct.pack_into("<6I", data, 32 + size, 0x2C, 24, 16_384, 4_096, 1, 0)
    path.write_bytes(data)


def main():
    (work / "png").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(10) as pool:
        # How large a picture has to be for its bytes: guess, measure once, correct.
        sides = {n: max(24, round(math.sqrt(b / 1.55))) for n, b in IMAGES.items()}
        for _ in range(2):
            list(pool.map(lambda kv: picture(*kv), sides.items()))
            catalog(work / "Try.xcassets", sides)
            got = disk_sizes(compiled(work / "Try.xcassets", work / "try"))
            sides = {n: max(24, round(s * math.sqrt(IMAGES[n] / max(got.get(n, 1), 1)))) for n, s in sides.items()}
        list(pool.map(lambda kv: picture(*kv), sides.items()))

        five = ["storm-hero", "sunrise-hero", "snow-hero", "onboarding-map", "paywall-globe"]
        small = {n: max(24, round(sides[n] * 0.37)) for n in five}
        older = {n: s for n, s in sides.items() if n != "storm-hero"}
        older["paywall-globe"] = round(sides["paywall-globe"] * 1.27)
        plans = {
            "app": (sides, "iphoneos", "17.0"), "old": (older, "iphoneos", "17.0"),
            "fixed": ({n: s for n, s in sides.items() if n not in ("sunrise-hero", "onboarding-map", "paywall-globe")}, "iphoneos", "17.0"),
            # An extension that carries pictures of the app once more.
            "widget": ({"storm-hero": sides["storm-hero"], "widget-backdrop": sides["widget-backdrop"]}, "iphoneos", "17.0"),
            "service": ({"cloud-texture": sides["cloud-texture"]}, "iphoneos", "17.0"),
            "watch": (small, "watchos", "10.0"),
            # What the widget has once it no longer carries pictures of the app.
            "lean": ({"widget-glyphs": sides["cloud-texture"]}, "iphoneos", "17.0"),
        }
        for _, (s, _, _) in plans.items():
            list(pool.map(lambda kv: picture(*kv), s.items()))

        def build(item):
            name, (s, platform, least) = item
            catalog(work / f"{name}.xcassets", s, "2x" if platform == "watchos" else "3x")
            return name, compiled(work / f"{name}.xcassets", work / name, platform, least)

        cars = dict(pool.map(build, plans.items()))
    for n, c in cars.items():
        print(f"{n:8} {c.stat().st_size / MB:6.2f} MB")

    # The apps of the sample, with real catalogs in them.
    def unpack(ipa, to, main_car):
        shutil.rmtree(to, ignore_errors=True)
        with zipfile.ZipFile(ipa) as z:
            z.extractall(to)
        app = to / "Payload" / "Nimbus.app"
        shutil.copy(cars[main_car], app / "Assets.car")
        shutil.copy(cars["widget"], app / "PlugIns/NimbusWidget.appex/Assets.car")
        shutil.copy(cars["service"], app / "PlugIns/NotificationService.appex/Assets.car")
        shutil.copy(cars["watch"], app / "Watch/NimbusWatch.app/Assets.car")
        return app

    new = unpack(sample / "Nimbus.ipa", work / "new", "app")
    old = unpack(sample / "Nimbus-7.3.2.ipa", work / "old-app", "old")

    def size(app):
        return sum(f.stat().st_size for f in app.rglob("*") if f.is_file())

    print(f"7.4.0 {size(new) / MB:.1f} MB, 7.3.2 {size(old) / MB:.1f} MB")

    shutil.rmtree(home, ignore_errors=True)
    archives = home / "Library/Developer/Xcode/Archives"
    now = datetime.now().replace(second=0, microsecond=0)

    def archive(name, base, bundle, version, number, when, target=None, strip=(), called=None):
        at = archives / when.strftime("%Y-%m-%d") / f"{called or name + when.strftime(' %d-%m-%Y, %H.%M')}.xcarchive"
        app = at / "Products/Applications" / f"{name}.app"
        app.parent.mkdir(parents=True)
        run("cp", "-cR", base, app)
        for path in strip:
            (app / path).unlink(missing_ok=True)
        if name != "Nimbus" and (app / "Nimbus").exists():
            (app / "Nimbus").rename(app / name)
        info = plistlib.loads((app / "Info.plist").read_bytes())
        info.update(CFBundleIdentifier=bundle, CFBundleShortVersionString=version, CFBundleVersion=number, CFBundleExecutable=name)
        (app / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        if target:
            # What is missing or too much goes on the model and the film of the tour.
            for rel in ("Models/Nowcast.mlmodelc/weights/weight.bin", "Onboarding/welcome.mp4", "Map/glyphs.pbf"):
                diff = round(target * MB) - size(app)
                f = app / rel
                if diff == 0 or not f.exists():
                    continue
                have = f.stat().st_size
                want = max(20_000, have + diff)
                data = f.read_bytes()
                f.unlink()
                f.write_bytes(data[:want] if want <= have else data + data[: want - have] + bytes(max(0, want - 2 * have)))
        plist = {"SchemeName": name, "Name": name, "CreationDate": when, "ArchiveVersion": 2, "ApplicationProperties": {"ApplicationPath": f"Applications/{name}.app", "CFBundleIdentifier": bundle, "CFBundleShortVersionString": version, "CFBundleVersion": number}}
        (at / "Info.plist").write_bytes(plistlib.dumps(plist))
        t = when.timestamp()
        os.utime(app, (t, t))
        return at

    nimbus = "com.example.nimbus"
    past = [
        ("7.1.0", "3902", datetime(2026, 9, 3, 10, 12), 82.4), ("7.1.1", "3921", datetime(2026, 9, 17, 16, 30), 82.5),
        ("7.2.0", "3968", datetime(2026, 10, 8, 11, 45), 84.9), ("7.2.0", "3975", datetime(2026, 10, 10, 15, 20), 84.2),
        ("7.2.1", "3990", datetime(2026, 10, 22, 9, 5), 84.2), ("7.3.0", "4031", datetime(2026, 11, 12, 17, 51), 85.9),
        ("7.3.1", "4060", datetime(2026, 11, 30, 10, 12), 84.7), ("7.3.2", "4087", datetime(2026, 12, 18, 16, 40), None),
        ("7.4.0", "4102", datetime(2026, 12, 20, 12, 15), None), ("7.4.0", "4111", datetime(2026, 12, 22, 18, 3), None),
    ]
    base = size(old) / MB
    for version, number, when, target in past:
        # Everything before 7.3.2 keeps its distance to that release.
        want = base + (target - 85.1) if target else {"4102": base + 0.3, "4111": base + 0.2}.get(number)
        archive("Nimbus", old, nimbus, version, number, when, want)
    # The website tells of builds at 08:47 and at 11:21. In the morning those are still to come.
    noon = now.replace(hour=12, minute=0) if now.hour >= 12 else now
    archive("Nimbus", new, nimbus, "7.4.0", "4119", noon - timedelta(hours=3, minutes=13), size(new) / MB + 0.5)
    last = archive("Nimbus", new, nimbus, "7.4.0", "4120", noon - timedelta(minutes=39), called="Nimbus")
    archive("Tides", old, "com.example.tides", "2.1", "88", now - timedelta(days=1, hours=2), 38.4, ["Onboarding/welcome.mp4", "Watch/NimbusWatch.app/NimbusWatch", "Watch/NimbusWatch.app/Assets.car", "Frameworks/Realm.framework/Realm", "Models/Nowcast.mlmodelc/weights/weight.bin", "Onboarding/forecast-tour.mp4", "Frameworks/NimbusKit.framework/NimbusKit", "PlugIns/NimbusWidget.appex/NimbusWidget", "Fonts/Inter-Variable.ttf"])

    # Where Xcode built it, and what from.
    project = home / "Developer/nimbus-ios"
    shutil.copytree(sample / "project", project)
    for name in ("storm-hero", "sunrise-hero", "snow-hero", "paywall-globe"):
        shutil.rmtree(project / f"App/Assets.xcassets/{name}.imageset", ignore_errors=True)
    shutil.rmtree(project / "App/Onboarding/Media.xcassets/onboarding-map.imageset", ignore_errors=True)
    for name in sides:
        into = project / ("App/Onboarding/Media.xcassets" if name == "onboarding-map" else "App/Assets.xcassets")
        into.mkdir(parents=True, exist_ok=True)
        shutil.copytree(work / "app.xcassets" / f"{name}.imageset", into / f"{name}.imageset")
    used = [n for n in sides if n not in ("sunrise-hero", "onboarding-map", "paywall-globe")]
    (project / "App/Weather/Home.swift").write_text("import SwiftUI\n\nstruct Home: View {\n    let kind: String\n\n    var body: some View {\n        VStack {\n            Text(kind)\n" + "".join(f'            Image("{n}")\n' for n in used) + "        }\n    }\n}\n")
    # Whose the frameworks are, and the libraries that have other names in the take about the launch (bench/ui/filmed.blood).
    owners = json.loads((sample / "owners.json").read_text())
    owners["rules"] += [{"module": name, "owner": owner} for name, owner in (("Realm", "@platform"), ("NimbusKit", "@platform"), ("Turf", "@maps"), ("NimbusAds", "@growth"), ("NimbusMeasurement", "@growth"))]
    (project / ".littmann-owners.json").write_text(json.dumps(owners))

    build = home / "Library/Developer/Xcode/DerivedData/Nimbus-fzqwhkxotbnevrdlaymcpgsuijok"
    maps = build / "Build/Intermediates.noindex/ArchiveIntermediates/Nimbus/IntermediateBuildFilesPath/Nimbus.build/Release-iphoneos/Nimbus.build"
    maps.mkdir(parents=True)
    shutil.copy(sample / "Nimbus-LinkMap-normal-arm64.txt", maps / "Nimbus-LinkMap-normal-arm64.txt")
    (build / "info.plist").write_bytes(plistlib.dumps({"WorkspacePath": str(project / "Nimbus.xcodeproj")}))

    # The same build for the simulator, which is the one that the tab Launch has Xcode start.
    products = build / "Build/Products/Release-iphonesimulator/Nimbus.app"
    shutil.copytree(sample / "launch/Nimbus.app", products)
    for path in (sample / "launch").glob("*-LinkMap-normal-arm64.txt"):
        at = build / "Build/Intermediates.noindex/Nimbus.build/Release-iphonesimulator" / f"{path.name.split('-LinkMap')[0]}.build"
        at.mkdir(parents=True)
        shutil.copy(path, at)
    built = (noon - timedelta(minutes=36)).timestamp()
    os.utime(products, (built, built))

    shutil.copy(sample / "Nimbus-7.3.2-LinkMap-normal-arm64.txt", home.parent / "home-work" / "old-LinkMap.txt")

    # The same release as the App Store gives it out, for the take in which somebody gets it from there.
    shop = work / "store-app/Payload/Nimbus.app"
    shutil.rmtree(shop.parent.parent, ignore_errors=True)
    shop.parent.mkdir(parents=True)
    run("cp", "-cR", old, shop)
    for path in ("Nimbus", *(f"Frameworks/{n}.framework/{n}" for n in ("Realm", "NimbusKit", "Turf")), *(f"PlugIns/{n}.appex/{n}" for n in ("NimbusWidget", "NotificationService"))):
        encrypted(shop / path)
    (work / "app.ipa").unlink(missing_ok=True)
    run("zip", "-q", "-0", "-r", "-X", work / "app.ipa", "Payload", cwd=shop.parent.parent)

    # The build after the advice was taken: no picture twice, none that nobody uses, one font. It is kept
    # aside until the film needs an archive that Xcode makes while the app is open.
    fixed = work / "fixed-app/Nimbus.app"
    shutil.rmtree(fixed.parent, ignore_errors=True)
    fixed.parent.mkdir()
    run("cp", "-cR", new, fixed)
    shutil.copy(cars["fixed"], fixed / "Assets.car")
    (fixed / "PlugIns/NimbusWidget.appex/Assets.car").write_bytes(cars["lean"].read_bytes())
    for rel in ("PlugIns/NotificationService.appex/Fonts/Inter-Variable.ttf", "PlugIns/NimbusWidget.appex/Fonts/Inter-Variable.ttf"):
        (fixed / rel).unlink(missing_ok=True)
    print(f"after the advice: {size(fixed) / MB:.1f} MB, last archive {size(last) / MB:.1f} MB")
    print(f"archives: {len(list(archives.glob('*/*.xcarchive')))} in {home}")


main()
