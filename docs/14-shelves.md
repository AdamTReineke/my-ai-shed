# 14 — Storage Shelves

Interactive model: open [`shelf-viewer.html`](../shelf-viewer.html) in a browser. Numbers: `node tools/shelves.js`. Strength of the shelves and floor together: [15 — Structural Analysis](15-structural-analysis.md).

**Status:** 2 floor + 2 + 1 chosen, with runners under the south legs. Printable build plan: [`14-shelves.html`](14-shelves.html).

## Requirements

- Usable interior 15' × 11' × 85" tall
  - 85" leaves room for the shop light bars. The trusses are higher: about 86¾" above the finished floor (87¼" wall height less the laminate)
- Finished floor is laminate over the 3/4" AdvanTech. The model assumes 1/2" for laminate plus underlayment; set `LAMINATE` in `tools/shelf-layout.js` to the real thickness
- North wall: 90" from the east end stays open so the wall panel by the door can come off for electrical inspection
- Tubs, 40 lb each, used interchangeably:

| Tub | Length | Width | Height |
|---|---|---|---|
| Greenmade (Costco) | 30.4" | 20.4" | 14.7" |
| HDX (Home Depot) | 28.6" | 19.6" | 15.2" |

Every slot is sized for 30.4" × 20.4" × 15.2", so either brand fits anywhere.

## Layout

- **South wall:** full length, two tubs deep, 8 columns
- **North wall, west 88½":** one tub deep, 4 columns
- **Aisle:** 39⅛"; tubs sit with the long side running front to back

The north shelves are one deep on purpose. Two deep there (turned sideways) leaves a 29" aisle, but a 30.4" tub has to slide fully out of the south shelves.

## Options

Lumber and 1/2" CDX plywood, including 10.4% tax, excluding screws. February 2026 Dunn prices.

| Stacking | Tubs | Shelving cost | Per tub | Headroom | Most tubs to move to reach one |
|---|---|---|---|---|---|
| 3 floor + 2 shelf | 100 | $171.30 | $1.71 | 3.8" | 5 |
| 2 floor + 2 shelf | 80 | $165.03 | $2.06 | 19.0" | 3 |
| 2 floor + 1 + 1 | 80 | $318.61 | $3.98 | 13.7" | 3 |
| 2 floor + 2 + 1, flat top rails | 100 | $335.48 | $3.35 | 1.0" | 3 |

### 2 floor + 2 + 1: add runners under the south legs

Same 100 tubs as 3 floor + 2, with less digging but three tubs per stack on the legs instead of two.

- **Weight:** 40 lb tubs are OK. The [frame model](15-structural-analysis.md) puts the center joist at 42% of capacity, or 48% with a 200 lb person over it. The earlier 25 lb limit came from a hand check that ignored load spreading to other joists
- **Subfloor:** this is the tight spot, at 79% under the south middle legs (up to 321 lb each). Lay a 2×4 on edge under each pair of south legs, front leg to back wall, and cut those legs 3½" shorter. That brings it to 53% for about $15, not included in the price above
- **Height:** the tubs only fit with the top shelf's 2×4 rails laid flat on the legs and 1" gaps instead of 1¼". That leaves 1/4" under the 85" limit while a top tub is lifted in. Use the 1/2" deck: with 3/4" AdvanTech, HDX tubs go over the limit
- **Top shelf joints:** flat rails sit on top of the legs. The top back ledgers are 2×4s ripped to 1½" square, so they don't hang into the tubs below
- **Strength:** flat rails are at 25% of bending capacity (31% by hand) with 0.07" sag

## Construction

- 2×4 ledger along the back wall, screwed into every stud
- 2×4 side ledgers, front to back, wherever a shelf end meets a wall (both ends on the south, west end on the north), also into every stud. They replace the legs there and tie the shelves to two or three walls
- 2×4 posts at the front (and middle, south side) every ~44", plus one at the open east end of the north shelves: 8 in all
- 2×4 rails on edge, screwed to the wall side of the posts
- Side ledgers sit 3½" lower than the back ledger so the rail ends rest on top of them; screw each rail down so it can't roll. No joist hangers. End-column tubs sit about 2⅜" off the wall, leaving about ⅞" beside the ledger
- 1/2" CDX deck, 8' grain front to back. One sheet makes a 48" length of south shelf, and its offcut makes the north shelf

These apply to the first three options. Worst case is 20 psf on the shelf. By hand, rails are at 27% of bending capacity and the deck at 54% with 0.16" sag; the frame model gives 21% and 40% with 0.13". Stacks put 46 psf on the floor, against the 60 psf design load in [3 — Floor Joists](3-joists.md).

South legs carry about 100–210 lb each (321 lb in 2+2+1), against roughly 1,400 lb of buckling capacity. The heaviest are the middle legs 44" either side of center, because the rails run past them; the rails end at the center legs.

### Legs and floor joists

The "Legs on joists" view in the viewer shows each leg over the 16" o.c. joists with its center-to-center offset. Only the center pair on the south side sits on a joist (3/4" off); the rest are 1¾" to 4⅜" off. Positions come from the model, and the laminate now hides the subfloor nail lines, so confirm joists from below or with a stud finder.

The joists are fine in every layout. The center joist is at 33–42% of capacity from the tubs and 40–48% with a 200 lb person over it. The hand check gave 62–104% and 93–135% because it left all of the load on one joist; in the frame model the subfloor hands more than half of it to the neighbors. Details are in [15](15-structural-analysis.md).

## Before building

- Legs stand on the laminate. If it is a floating floor, don't screw them through it: that pins the floor and it can buckle. Hold the legs with the rails and ledger instead.
- Measure real tubs, including handles and lid clips, and confirm how the two brands stack on each other. The model uses listed sizes.
- Screws are not priced yet. The build plan has the screw schedule and deck pattern. Joint forces and starting sizes are in [15](15-structural-analysis.md#joint-forces). Where two rails meet on a center leg, stand a 2×3 under them so they rest on wood instead of hanging from screws near their ends.
- Ledgers, rails and decks are drawn wall to wall with no slack. Measure each wall and trim to fit.
- Seismic category D: nothing in this design stops tubs sliding off the shelf. Plan a strap or front lip.
- The clear zone is drawn 36" deep, the usual electrical working space. Confirm with the inspector.
