---
name: What the sizes mean
title: Which *size?*
about: Installed size, download size, and why the App Store shows different numbers from your build.
lead: An app has more than one size. Littmann measures the build that you made, and says exactly what it counts.
---
## Installed {#installed}

The bytes of all files in the app, unpacked. This is what the app takes on a device, or close to it, and what Littmann shows first.

It is the sum of the files, not rounded up to the blocks of a disk, and not cut down for one device.

## Download {#download}

The bytes of the same files, compressed as they are in the `.ipa`. An archive is not compressed, so it has no download size. On the command line, `--estimate-deflate` works one out.

## The App Store {#store}

The App Store shows different numbers, and they are right as well:

- It makes a variant for each device. An iPhone gets only its own images.
- It encrypts the code, which then hardly compresses. So the download is larger than your `.ipa` suggests.

Those numbers are in App Store Connect after an upload. For any app that is out, [App Store in Littmann](/docs/app/#store) shows the one that people see there, and writes it in the same way. It is good for comparing apps with each other, and not for comparing one with your build. To see whether a change made the app smaller, compare two builds that were made the same way. The difference is what counts, and it goes in the same direction.

## Small images {#small}

Xcode packs the small images of a catalog into shared sheets, and nothing says how much of a sheet one image takes. Littmann works it out from its pixels and calls it an estimate. For many icons together that is close to what they take. For a single one it can be off by a factor of three, because a plain icon compresses better than a detailed one.

## Megabytes {#mb}

In Littmann, 1 MB is 1,048,576 bytes, and sizes are rounded down. The Finder counts 1,000,000 bytes, so it shows a larger number for the same app. So does the App Store, and only its own sizes are written like that in Littmann too. JSON has exact bytes.

## What could go {#reclaimable}

The size next to a finding is a careful estimate. Where it was measured in the app, it is the least that you get back, except for [small images](/docs/sizes/#small). Where it could only be measured in the files of the project, it says about how much. JSON says which one it is, in `reclaimable_basis`. It is 0 when the effect is real and nobody can know its size before the next build, as with a build setting.
