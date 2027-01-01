// What the command says about Nimbus, shortened for the front page. Every number is from a real run on the
// app of the demo; `<b>` is what somebody typed, and `<u>` what matters.
export const measure = `<b>$ littmann summary Nimbus.xcarchive --project . \\
    --save-snapshot base.json --format markdown</b>

Install bytes   94,193,222
Findings        21

1. Asset 'storm-hero' is in 2 catalogs of the app
   Frees <u>1,639,025</u> bytes. Severity high, confidence high.
   Fix: Move the shared assets to a framework that the app
   and its extensions embed
   - app: Assets.car
   - app: PlugIns/NimbusWidget.appex/Assets.car
   - project: App/Assets.xcassets/storm-hero.imageset`
export const prove = `<b>$ littmann diff base.json head.json --format markdown</b>

                  Base         Head        Change
Version        7.4.0 (4120)  7.4.1 (4125)
Install bytes   94,193,222   88,030,558   <u>−6,162,664</u>

Resolved findings
1. Asset 'storm-hero' is in 2 catalogs of the app
2. 3 identical copies of Inter-Variable.ttf, 792 KB each
3. 'sunrise-hero' (1.3 MB) is in the asset catalog, and
   nothing refers to it
   5 more`
export const guard = `<b>$ littmann diff main.json pull-request.json \\
    --budget-install-delta 1048576 --fail-on-new-findings high \\
    --format markdown</b>

Budget                    Limit        Actual
--budget-install-delta    +1,048,576   +5,871,417   <u>broken</u>
--fail-on-new-findings    0            +2           <u>broken</u>

<b>$ echo $?</b>
1

<i>What runs at the start has budgets too:</i> littmann launch … --budget-before-main 100`
