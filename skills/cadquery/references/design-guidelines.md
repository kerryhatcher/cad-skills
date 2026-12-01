# Design guidelines for parts that you can manufacture

These are general rules to change a CadQuery model into a part that a machine can make. If the user does not tell you the manufacturing method, get it from the user. As an alternative, use FDM 3D printing for hobby parts and prototypes, and tell the user. Put the selected values in the parameter block, not in the code of the chain.

## General rules (all methods)

- Make the model in **millimeters**, at nominal dimensions. Put the fit clearances in named parameters (`clearance = 0.3`).
- Each pair of mating parts must have an explicit clearance or interference value. Run `inspect_model.py --interference` on the assembly.

## Screw holes

Select the hole diameter for its function and the manufacturing method.

| Function | Diameter and process |
|---|---|
| The screw passes freely through a part | Use a clearance hole larger than the largest screw diameter that passes through it. Select the fit from [ISO 273](https://www.iso.org/standard/4183.html) for general-purpose metric screws. |
| A self-tapping screw makes its thread in plastic | Use a pilot hole larger than the screw core diameter and smaller than the major diameter (across the thread crests). Use the dimensions for the screw and plastic from the screw manufacturer. |
| A machine screw engages an internal thread made with a tap | Use a tap drill diameter smaller than the major diameter. Select it for the thread pitch, material, and tap type. |
| A heat-set insert holds the screw | Use the hole dimensions from the insert manufacturer. |

Use one diameter parameter for the clearance hole and one for the pilot hole in the mating part.

### Pilot holes for printed plastic

1. Select a self-tapping screw for the plastic. Get the core and major diameters from the screw drawing.
2. Use the manufacturer's pilot diameter, boss diameter, and length of thread engagement as initial values. In the area of thread engagement, make sure that the finished pilot diameter is between the core and major diameters.
3. Print a test coupon with the boss geometry, material, orientation, and slicer settings for the part. Measure the printed holes. Adjust the CAD diameter or slicer compensation until the measured diameter agrees with the target.
4. Install the specified screw in the coupon. Make sure that the screw seats at the specified torque without cracks or damage to the threads. For a blind hole, make sure that the screw point does not touch the bottom before the head seats.

For example, EJOT gives `0.8 × major diameter` for DELTA PT screws in many thermoplastics. This gives a 2.4 mm target for a 3 mm DELTA PT screw. The ratio applies to this screw family. Use a test coupon to examine the fit in the printed material. [EJOT DELTA PT boss design](https://www.ejot.com/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf#page=1). [Prusa fit guidance](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135).

If the plastic cracks during screw installation, examine a tapped hole or an insert for the material. For a standard machine screw in plastic, use a tapped hole, an insert, or a nut. [Formlabs guidance for printed parts](https://formlabs.com/blog/adding-screw-threads-3d-printed-parts/).

### Holes for taps

Use the tap manufacturer's drill data for the thread and material. Forming taps usually use a larger drill than cutting taps for the same thread. For example, the Gühring chart gives 2.5 mm for an M3 × 0.5 cutting tap at approximately 75% thread. [Gühring tap drill chart](https://guhring.com/media/catalogs/lgbkp3ieki4.pdf#page=2).

For a drilled and tapped part, model the tap drill hole. Specify the thread, tolerance class, and full thread depth on the drawing. Tap the hole by hand or by machine before you install the screw. [ISO metric diameter and pitch combinations](https://www.iso.org/standard/85105.html).

For a blind hole, add depth for the tap chamfer, chips from a cutting tap, and the drill point. [OSG depth guidance](https://faq.osg.co.jp/faq/show/18134?back=front%2Fcategory%3Ashow&category_id=612&page=1&site_domain=en&sort=sort_access&sort_order=desc).

### Example dimensions

The table gives dimensions in millimeters. The clearance holes use the ISO 273 medium series. The tap drill values are examples for cutting taps and the listed coarse pitches. Compare the head dimensions with the screw drawing. Use the dimensions from the insert manufacturer for the selected insert.

| Screw and pitch | Clearance hole | Tap drill | Counterbore Ø / depth (SHCS) | Countersink Ø (90°) | Example heat-set insert hole |
|---|---|---|---|---|---|
| M2 × 0.4 | 2.4 | 1.6 | 4.4 / 2.1 | 4.4 | 3.2 |
| M2.5 × 0.45 | 2.9 | 2.05 | 5.5 / 2.6 | 5.5 | 3.6 |
| M3 × 0.5 | 3.4 | 2.5 | 6.5 / 3.2 | 6.5 | 4.0–4.2 |
| M4 × 0.7 | 4.5 | 3.3 | 8.0 / 4.3 | 8.6 | 5.6 |
| M5 × 0.8 | 5.5 | 4.2 | 10.0 / 5.3 | 10.4 | 6.4 |
| M6 × 1 | 6.6 | 5.0 | 11.0 / 6.4 | 12.4 | 8.0 |

## FDM 3D printing

If you will print the part, use the related skills:

- **`print-prep`**: orientation, printability, FDM design rules.
- **`structural-analysis`**: FEA and layer adhesion.
- **`prusaslicer`**: slice for a Prusa MK4 or MK4S.

| Feature | Rule |
|---|---|
| Wall thickness | 2 × nozzle width or more (0.8 mm for a 0.4 mm nozzle). Typical: 1.2 mm to 2.0 mm. Structural: 2.4 mm or more |
| Floor and roof | 4 to 5 layers or more (approximately 1.0 mm with 0.2 mm layers) |
| Clearance, sliding fit | 0.2 mm to 0.3 mm on each side |
| Clearance, loose fit or print-in-place | 0.4 mm to 0.5 mm on each side |
| Press fit | 0 mm to 0.1 mm (print a test coupon) |
| Holes | Measure a test coupon. Adjust the CAD diameter or slicer compensation to get the specified hole diameter |
| Overhangs | 45° from vertical or less with no support. Chamfer the bottom edges (45°). Do not fillet them |
| Bridges | Keep them shorter than 10 mm to 20 mm |
| Minimum feature | 0.8 mm or more. Text: stroke of 0.6 mm or more, emboss or engrave depth of 0.4 mm or more |
| Bosses for self-tapping screws | Use the [pilot hole procedure](#pilot-holes-for-printed-plastic). Fillet the bottom of the boss |
| Bed face | Make one large flat face that sits on the build plate (frequently `<Z`) |
| Export | `.3mf` or `.stl` with `tolerance=0.01–0.05` |

Large prints must not have sharp inner corners (they increase the stress). Add small fillets (0.5 mm to 1 mm) on inner corners that hold a load.

## CNC milling

| Feature | Rule |
|---|---|
| Inner vertical corners | Radius equal to or more than the tool radius (1/3 of the pocket depth or more is better). A mill cannot make a sharp inner corner. Fillet the `edges("|Z")` of pockets |
| Pocket depth | 3 to 4 × tool diameter or less |
| Walls | 0.8 mm or more for metal, 1.5 mm or more for plastic |
| Holes | Standard drill dimensions. Depth: 4 to 6 × Ø or less. If it is important, blind holes get a 118° drill point |
| Fixtures | Make flat, parallel reference faces. Use as few setups as possible (put the features on as few sides as possible) |
| External edges | Use a chamfer (0.3 mm to 0.5 mm), not a fillet, if the edge is not visible. A chamfer costs less |
| Threads | Use the [procedure for holes for taps](#holes-for-taps) |

## Laser and waterjet (2D)

- Make the part as a `Sketch` or a planar face. Export the outline at z=0 to `.dxf` (`faces("<Z")`).
- Kerf: approximately 0.1 mm to 0.2 mm (laser), 0.8 mm to 1.0 mm (waterjet). For tight fits, offset the outlines by kerf/2.
- Slots and tabs: slot width = material thickness + fit allowance. Make the material thickness a parameter (the thickness of sheets changes by ±10%).
- Minimum hole Ø: approximately the material thickness. Minimum web: approximately the material thickness.

## Sheet metal (approximate method in CadQuery)

CadQuery cannot unfold sheet metal. Make bends as profiles with a constant thickness (L or U extrusions). The inner radius must be equal to or more than the thickness. Keep holes at a distance of 2× thickness or more from bends. For flat patterns, calculate the bend allowance: `BA = angle_rad × (R + K × T)` with K ≈ 0.33 to 0.45.

## Injection molding (only if the user tells you)

Use walls with a constant thickness (1.5 mm to 3 mm). Use a draft of 1° to 2° on faces that are parallel to the pull direction (`extrude(..., taper=1)` or `func.draft`). Make ribs 60% of the wall thickness or less. Use large radii. Do not use undercuts, unless the mold design has a function for them.
