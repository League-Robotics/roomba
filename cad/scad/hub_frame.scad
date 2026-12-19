// Hub frame: a LEGO frame the Waveshare USB hub is riveted to, so the hub pins
// onto a LEGO plate on the robot. FIRST DRAFT 2026-12-18, not printed.
//
// Eric, 2026-12-18: three LEGO beams joined by thin connections (2 to 4 high,
// about three of them), not a full plate. The two outer beams go under the
// hub's two slotted rails and have a flat top with oval tabs that go up
// through the slots; he slides the hub over them and melts them down. "9 by
// whatever."
//
// The hub's slots are 80 apart, ten LEGO units, so the outer beams are rows 1
// and 11 and the frame is 9 x 11 holes (both odd, as his plates are).
//
// Datum, mm: x = y = 0 the middle of the frame, z = 0 its underside (the face
// on the LEGO plate). The beams run along x; the hub's two slot rows are at
// y = +-40.
//
// One print, as it stands (underside on the bed, tabs up), no supports.
//
// Needs cad-cam-models (proj/CAD/gears) next to robot-projects, for the LEGO
// fits (scad/lego.scad).
//
// part: "frame" (also the print) | "hub_sheet" | "hub_body" | "pins" | "none"

include <../../../../CAD/gears/scad/lego.scad>

/* [What to make] */
part = "frame"; // [frame, hub_sheet, hub_body, pins, none]

/* [Measured] */
// The hub's slots, Eric, 2026-11-05 (carvera/design/usb-hub-rack)
slot_l = 10;        // slot, end to end, along its row
slot_w = 3.6;       // slot, across
slot_pitch = 20;    // along a row, three slots
row_gap = 80;       // between the two rows
sheet_t = 2;        // the hub's bottom sheet (his estimate)

/* [Guessed] */
// The hub's outline, scaled from his photo for the Carvera rack; only for the viewer
hub_sheet = [63, 86.6];
hub_body = [66, 73, 25];

/* [Our picks] */
beam_cells = 9;     // each beam's length, holes ("9 by whatever")
link_h = 4;         // the connections' height (Eric: 2 or 4), on the underside so they print on the bed
link_w = pd_cell;   // one cell wide
link_x = [-32, 0, 32];   // three connections (Eric: maybe three), on hole columns
tab_clr = 0.2;      // tab to slot, each side (the Carvera rack's hooks fitted with this)
tab_over = 3;       // tab above the hub's sheet, to melt down
tab_chamfer = 0.5;  // lead-in on the tab's top
corner_r = 3.8;     // the outer corners, as a liftarm's end
// Pin holes, top to bottom: all nine in the middle beam; only the end cells of
// the outer beams, so their tops stay flat under the hub's rails and no hole
// comes near a tab
outer_hole_cols = [-32, 32];

/* [Hidden] */
$fn = 64;
e = 0.01;
u = pd_unit;                        // 8
t = pd_cell;                        // 7.6: the beams' height and width
rows = row_gap / u + 1;             // 11
half = [beam_cells * u / 2 - pd_edge, rows * u / 2 - pd_edge];
beam_y = [-row_gap / 2, 0, row_gap / 2];
tab = [slot_l - 2 * tab_clr, slot_w - 2 * tab_clr, sheet_t + tab_over];
tab_x = [-slot_pitch, 0, slot_pitch];
function cx(i) = (i - (beam_cells + 1) / 2) * u;
mid_hole_cols = [for (i = [1 : beam_cells]) cx(i)];

echo(size = [2 * half.x, 2 * half.y, t + tab.z], rows = rows, tab = tab,
     n_holes = len(mid_hole_cols) + 2 * len(outer_hole_cols));
assert(abs(rows - round(rows)) < e && rows % 2 == 1, "the slot rows are not an even number of units apart");
assert(max(tab_x) + slot_l / 2 < half.x, "a slot is off the beam");
for (h = outer_hole_cols, x = tab_x)
    assert(abs(h - x) > pd_cb_r + tab.x / 2 + 1.5, "a pin hole is too close to a tab");
assert(hub_sheet.x <= 2 * half.x + 1 && hub_sheet.y <= 2 * half.y + 1, "the hub's sheet overhangs the frame");

module obround(l, w) hull() for (s = [-1, 1]) translate([s * (l - w) / 2, 0]) circle(d = w);

module frame() {
    difference() {
        intersection() {
            linear_extrude(t + tab.z + 1) offset(r = corner_r)
                square([2 * (half.x - corner_r), 2 * (half.y - corner_r)], center = true);
            union() {
                for (y = beam_y) translate([-half.x - 1, y - t / 2, 0]) cube([2 * half.x + 2, t, t]);   // beams
                for (x = link_x) translate([x - link_w / 2, -row_gap / 2, 0]) cube([link_w, row_gap, link_h]);   // connections
                // tabs, up through the hub's slots
                for (s = [-1, 1], x = tab_x) translate([x, s * row_gap / 2, t - e]) hull() {
                    linear_extrude(tab.z - tab_chamfer) obround(tab.x, tab.y);
                    linear_extrude(tab.z) obround(tab.x - 2 * tab_chamfer, tab.y - 2 * tab_chamfer);
                }
            }
        }
        for (x = mid_hole_cols) translate([x, 0, 0]) pd_pin_hole(t);
        for (s = [-1, 1], x = outer_hole_cols) translate([x, s * row_gap / 2, 0]) pd_pin_hole(t);
    }
}

// ---- Not printed, for the viewer ----

// The hub's bottom sheet with its six slots, lying on the beams
module hub_sheet() translate([0, 0, t]) linear_extrude(sheet_t) difference() {
    offset(2) offset(-2) square(hub_sheet, center = true);
    for (s = [-1, 1], x = tab_x) translate([x, s * row_gap / 2]) obround(slot_l, slot_w);
}
// Its body: size a guess
module hub_body() translate([-hub_body.x / 2, -hub_body.y / 2, t + sheet_t]) cube(hub_body);
// 2L pins down into the plate: the four corners and the middle beam's ends, as plain cylinders
module pins() for (p = concat([for (s = [-1, 1], x = outer_hole_cols) [x, s * row_gap / 2]], [[-32, 0], [32, 0]]))
    translate([p.x, p.y, -u]) cylinder(d = 4.8, h = 2 * u - 0.4);

if (part == "frame") frame();
else if (part == "hub_sheet") hub_sheet();
else if (part == "hub_body") hub_body();
else if (part == "pins") pins();
