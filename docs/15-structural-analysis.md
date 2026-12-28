# 15 — Structural Analysis: Shelves and Floor

A frame model of the proposed [storage shelves](14-shelves.md) and the floor under them. This is a planning aid, not an engineer's review.

To see it, open [`shelf-viewer.html`](../shelf-viewer.html) and tick **Color boards by load**. Pick a load case, then click any board or the floor for its numbers.

## Answer

All four layouts pass on strength at 40 lb per tub. The subfloor under the legs is the weakest point in 2+2+1. The floor joists have plenty left.

Highest share of capacity used, all tubs in place at 40 lb:

| Layout | Subfloor under a leg | Worst joist | Center joist | Center joist with 200 lb person | Rails | Deck | Heaviest leg |
|---|---|---|---|---|---|---|---|
| 3 floor + 2 | 53% | 41% | 35% | 41% | 21% | 40% | 204 lb |
| 2 floor + 2 | 52% | 40% | 33% | 40% | 20% | 39% | 206 lb |
| 2 floor + 1 + 1 | 53% | 39% | 36% | 43% | 13% | 23% | 209 lb |
| 2 floor + 2 + 1 | **79%** | 47% | 42% | 48% | 25% | 41% | 321 lb |

- With 60 lb tubs beside the center legs, the 2+2+1 subfloor reaches 89%.
- The worst joist with a person on the floor is an end joist, at 54–56% in every layout. Wall and roof weight matter more there than the shelves.
- The subfloor result depends on how far a leg's load is assumed to spread. See [Limits](#limits). That is why the runner below is worth adding for 2+2+1.

### Cheap fix for 2+2+1

Lay a 2×4 on edge under each pair of south legs, from the front leg to the back wall, and cut those legs 3½" shorter. That takes three pieces about 62" long, or three studs for about $15. The runner is 1½" wide, so it fits in the lane between tubs. The model holds the runner upright, so it doesn't check for the runner rolling sideways: screw a ½" plywood plate to both sides of each leg foot, lapping the runner (see the [build plan](14-shelves.html)).

| 2+2+1 subfloor | All tubs 40 lb | 60 lb tubs at center |
|---|---|---|
| As drawn | 79% | 89% |
| With runners | 53% | 69% |
| Shelf tubs at 25 lb, no runners | 55% | – |
| Only top-shelf tubs at 25 lb | 71% | – |
| Block under the subfloor at the two outer middle legs | 65% | – |

Blocking at midspan, a strongback, or doubling the center joist don't help the subfloor, and the joists don't need them.

## How much does the subfloor spread the load?

The center joist keeps a little under half. Compared with the same legs standing on one joist by itself, the bending splits like this:

| Joist | Share of the lone-joist bending |
|---|---|
| Center | 45% (41–50% across soft and stiff subfloor) |
| Next on each side | 20% west, 17% east |
| Second on each side | about 10% each |

A person standing over the center joist spreads about the same way: it keeps 45%.

### Why the hand check was higher

Center joist, largest midspan bending from tubs only:

| | 3+2 | 2+2 | 2+1+1 | 2+2+1 |
|---|---|---|---|---|
| Hand check in `tools/shelves.js` | 68–81% | 62–75% | 67–82% | 83–104% |
| Frame model, no load spreading | 64% | 59% | 67% | 80% |
| Subfloor stiffness added | 47% | 41% | 47% | 52% |
| Wall and roof weight on the overhangs added | 25% | 20% | 24% | 30% |

With no spreading, the model lands near the low end of the hand check, so the two agree on the basics. The rest of the gap has two causes: the subfloor shares load, and the wall and roof weight on the 18" overhangs bends the joists up between the beams. After that, bending over the beam governs, which is why the main table shows 33–42% rather than these last-row figures.

## Joint forces

Largest force at any one joint, over every load case. Earthquake forces may use screws at 1.6 times their normal capacity.

| Joint | 3+2 | 2+2 | 2+1+1 | 2+2+1 |
|---|---|---|---|---|
| Rail to leg, down (gravity / quake) | 214 / 236 lb | 218 / 241 lb | 119 / 120 lb | 214 / 231 lb |
| Flat top rail resting on a leg | – | – | – | 127 / 141 lb |
| Rail end resting on side ledger | 85 / 110 lb | 84 / 108 lb | 50 / 60 lb | 86 / 112 lb |
| Back ledger to each stud, down | 57 / 81 lb | 57 / 81 lb | 32 / 41 lb | 57 / 81 lb |
| Back ledger to each stud, pull-out | 100 / 149 lb | 99 / 147 lb | 63 / 86 lb | 99 / 148 lb |
| Side ledger to each stud, down | 80 / 99 lb | 78 / 96 lb | 54 / 59 lb | 83 / 102 lb |

A #10 wood screw in Hem-Fir carries about 100 lb sideways, and about 100 lb of pull-out per inch of thread in the stud. Starting point:

- **Rail to leg, where the rail runs past:** three #10 × 3".
- **Rail to leg, where two rails meet:** each rail gets only ¾" of the leg, so screws there will likely split the end. Stand a 2×3 (or a 2×4 ripped to 2½") under the rails against the leg, so the rails rest on wood. A full 2×4 is too wide for the 2⅞" lane between tubs.
- **Ledger to stud:** two #10 × 3½" screws per stud. That passes through the 1½" ledger and the 1/2" CDX wall covering and leaves 1½" in the stud. A 3" screw leaves only 1", which is too short for full side load.
- **Back ledger joint at x = 90":** two ledger ends share one stud, with ¾" each. Predrill, or move the joint.

## What was modeled

- **Geometry** comes straight from `tools/shelf-layout.js` and the `model/*.scad` files through `tools/fea/export.js`.
- **Solver:** [PyNite](https://github.com/JWock82/Pynite) 3.4.0, a Python frame package. It is a good fit here: free, scriptable, and able to handle releases and springs. A separate sparse solve reuses its matrix so hundreds of load positions run in under a minute.
- **Floor:** every 2×8 joist, the rims and both built-up beams, on springs at the posts. The 3/4" AdvanTech is a grid of strips with different stiffness each way. Tongue-and-groove edges pass shear but no bending. There is no glue, so the panels and joists do not act as one section.
- **Shelves:** every leg, rail, ledger and 1/2" CDX deck. Rail and ledger joints are pinned. Legs, decks and tubs push down only and can lift off.
- **Laminate** counts as weight only.
- **Joist blocking** exists only over the two beams, so nothing else was assumed to spread load at midspan.

### Values used

| Item | Value | Source |
|---|---|---|
| Lumber bending, shear, stiffness | as in `tools/constants.js` | NDS Hem-Fir #2 |
| Hem-Fir crushing across the grain, 405 psi | added | NDS Supplement |
| AdvanTech 23/32": shear 365 lb/ft; bending 1,250 / 710 in-lb/ft | worked back from Huber's load table | Huber HUB 9118 |
| 1/2" CDX, 32/16 | published | APA D510 Table 9 |
| Creep on sag | ×2 floor and panels, ×1.5 shelf lumber | NDS 3.5.2, APA D510 |
| Sag limits | L/240 lumber and subfloor, L/180 decks | common practice |

Huber doesn't list shear and bending strength directly. Working back from its table at 12", 16", 19.2" and 24" spacing gives the same numbers each time. Any 24" o.c. OSB would have only 250 lb/ft of shear, and with that the 2+2+1 subfloor would be at **115%**. So the 2+2+1 result depends on the panels being AdvanTech.

### Load cases

All include the weight of the boards, floor, walls and roof.

1. All tubs at 40 lb
2. Tubs in every other bay (both ways round)
3. Tubs in the center bays only
4. 60 lb tubs beside the center legs, 40 lb elsewhere
5. All tubs plus a 200 lb person, stepped along the aisle
6. All tubs plus roof snow
7. All tubs plus an earthquake push east, west, north and south

**Earthquake:** ASCE 7-16 equation 13.3-3, with S<sub>DS</sub> = 1.25, the top of seismic category D. The push is 0.375 of the weight, or 0.26 at working-stress level, plus 0.175 up or down. That is 490–766 lb on the whole shelf unit. No member gets close to its limit, no leg lifts, and friction holds the feet.

**The tubs will probably slide.** Peak floor shaking could reach about 0.5 g, and plastic on plywood grips at roughly 0.2–0.4 g. The strap or front lip in [14](14-shelves.md) is still needed.

## Validation

`tools/fea/validate.py` runs these; all pass.

| Check | Difference |
|---|---|
| Simple, two-span and overhanging beams, and a beam with a hinge, against textbook formulas | 0.3% or less |
| Square plate, even and center load (Timoshenko) | 1.5%, 1.8% |
| Subfloor-type panel, stiffer one way, against a series solution | 0.5% or less |
| Leg carries load pushed down, and nothing pulled up | exact |
| Whole 3+2 model against PyNite's own solver | no difference |
| Reactions equal loads, and every joint balances | to rounding |
| Grid refined from 8" to 2" (2+2+1) | center joist and legs within 2%; subfloor shear 74% → 78%, then steady |

## What if the inputs are wrong?

Each uncertain input was run low and high: subfloor stiffness, seams, joint stiffness, joist stiffness (including stiff joists beside soft ones), shelf lumber, and wall weight.

- **Joists:** never a problem. The worst is 56% from tubs and 71% with a person, with walls and roof 50% heavier.
- **Subfloor:** none of these moves it more than about 3 points. Panel strength does, as noted above.
- **Leg lengths:** cutting the center pair 1/8" too long adds 23–58 lb to those legs in 2+2+1, or up to 78 lb in 2+1+1. Cut the legs to match the floor.
- **Tubs left full for more than ten years:** divide every percentage by 0.9. The 2+2+1 subfloor goes to 88%, or 98% with the 60 lb tubs.
- **Stud-grade 2×4s:** rails would use about 1.7 times as much, still under half.

## Limits

- **Subfloor under a leg.** Shear is averaged over a 12" width, the basis panel ratings use. Assuming the load spreads at only 45° from the foot gives a width of 7–8" and a result about 1.6 times higher: roughly 130% for 2+2+1 and 87% for the others. As a separate yardstick, the PS 2 standard requires 24" o.c. floor panels to survive at least 550 lb on a small spot in a short test. The heaviest 2+2+1 leg, 321 lb for years, is 1.7 times below that; the other layouts are about 2.6 times below. The runners remove most of this doubt.
- **Deck sag.** With 60 lb tubs the 1/2" CDX sags about 0.18", 8–11% over L/180, in every layout except 2+1+1. It is an appearance limit; strength is under 50%.
- **Panel seams** are moved to the nearest joist center; as drawn, some butt joints fall at a joist's edge.
- **Not checked:** screw splitting, wall studs under the ledger load, the piers and soil (the largest pier load is 3,680 lb with snow, against about 6,220 lb in [1 — Piers](1-piers.md)), and other decks or tub sizes.

## Confirm on site

- The grade stamp on the shelf 2×4s. Dunn's "Framing Stud" may not be #2.
- Joist positions under the legs. The model uses the drawn layout.

## Rerun

After any change to the shelves or the model files:

```bash
node tools/fea/export.js
uv venv --python 3.12 tools/fea/.venv    # first time only
uv pip install --python tools/fea/.venv/bin/python -r tools/fea/requirements.txt    # first time only
tools/fea/.venv/bin/python tools/fea/validate.py
tools/fea/.venv/bin/python tools/fea/run.py
```

On Windows the interpreter is `tools/fea/.venv/Scripts/python.exe`. The viewer warns when the saved results are older than the drawing. Full numbers are in `tools/fea/results/shelf-analysis.json`.

## Sources

- AWC, *National Design Specification for Wood Construction* and its Supplement
- APA D510, *Panel Design Specification*, 2020
- Huber Engineered Woods, HUB 9118, AdvanTech uniform load table
- NIST PS 2-18, *Performance Standard for Wood Structural Panels*, Table 2
- ASCE 7-16, chapter 13; FEMA P-2192 for the category D range
