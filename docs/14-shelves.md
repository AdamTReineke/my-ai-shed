# 14 — Storage Shelves

Interactive model: open [`shelf-viewer.html`](../shelf-viewer.html) in a browser. Numbers: `node tools/shelves.js`.

**Status:** proposal. Stacking option not chosen yet.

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

Lumber and 1/2" CDX plywood, including 10.4% tax, excluding screws and joist hangers. February 2026 Dunn prices.

| Stacking | Tubs | Shelving cost | Per tub | Headroom | Most tubs to move to reach one |
|---|---|---|---|---|---|
| 3 floor + 2 shelf | 100 | $171.30 | $1.71 | 3.8" | 5 |
| 2 floor + 2 shelf | 80 | $163.26 | $2.04 | 19.0" | 3 |
| 2 floor + 1 + 1 | 80 | $318.61 | $3.98 | 13.7" | 3 |

## Construction

- 2×4 ledger along the back wall, screwed into every stud
- 2×4 side ledgers, front to back, wherever a shelf end meets a wall (both ends on the south, west end on the north), also into every stud. They replace the legs there and tie the shelves to two or three walls
- 2×4 posts at the front (and middle, south side) every ~44", plus one at the open east end of the north shelves: 8 in all
- 2×4 rails on edge, screwed to the wall side of the posts
- Rails butt into the face of the side ledgers in 2×4 joist hangers (Simpson LUS24 or similar), 5 per shelf level. No toe-screws or end-grain screws, and don't drop the ledger to rest the rails on it: that blocks the top floor tubs
- 1/2" CDX deck, 8' grain front to back. One sheet makes a 48" length of south shelf, and its offcut makes the north shelf

Worst case is 20 psf on the shelf: rails at 27% of bending capacity, deck at 54% with 0.16" sag. Stacks put 46 psf on the floor, against the 60 psf design load in [3 — Floor Joists](3-joists.md).

Legs carry about 105–190 lb each at interior posts (up to 290 lb on conservative assumptions), against roughly 1,400 lb of buckling capacity.

### Legs and floor joists

The "Legs on joists" view in the viewer shows each leg over the 16" o.c. joists with its center-to-center offset. Only the center pair on the south side sits on a joist (3/4" off); the rest are 1¾" to 4⅜" off. Positions come from the model, and the laminate now hides the subfloor nail lines, so confirm joists from below or with a stud finder.

The center joist is the tightest: about 68% of bending capacity from the tubs, and about 99% with a 200 lb person standing right over it, ignoring any load the subfloor spreads to neighboring joists. Keep the lightest shelf tubs near the center legs.

## Before building

- Legs stand on the laminate. If it is a floating floor, don't screw them through it: that pins the floor and it can buckle. Hold the legs with the rails and ledger instead.
- Measure real tubs, including handles and lid clips, and confirm how the two brands stack on each other. The model uses listed sizes.
- Rail-to-post screws, ledger screws and joist hangers are not sized or priced yet.
- Ledgers, rails and decks are drawn wall to wall with no slack. Measure each wall and trim to fit.
- Seismic category D: nothing in this design stops tubs sliding off the shelf. Plan a strap or front lip.
- The clear zone is drawn 36" deep, the usual electrical working space. Confirm with the inspector.
