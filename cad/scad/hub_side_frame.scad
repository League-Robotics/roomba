// Hub side frame: a LEGO plate with three tabs on one 7.6 edge, so the
// Waveshare USB hub stands on the plate with its mounting ear hanging down
// that edge. THIRD DRAFT 2026-12-21, not printed.
//
// Eric, 2026-12-21: "another one, which mounts on the side, and has LEGO pin
// holes." Then, of the first draft (an upright wall with the slot rows left
// and right): "the mount tabs are up and down, not on the sides. You are
// basically making a LEGO plate with three mounting tabs on the 7.6 mm side.
// The ports need to be on the sides, you have them on the top and bottom."
//
// Of the second draft (the hub's body out beyond the edge): "rotate the hub so
// its body is over the plate, the tab is hanging off the side, and the body
// of the hub is resting on the top of the plate."
//
// So: the plate lies flat and pins down. The hub stands on end ON the plate,
// its body's end face resting on the plate's top. Its sheet stands against the
// plate's edge, and the sheet's ear, which is longer than the body, hangs down
// that edge. The ear's three slots go over three tabs on the edge; the high
// row of slots is not used. The ports are on the hub's two long faces, which
// face left and right.
//
// Datum, mm, as it lies on the robot: x along the tab edge, 0 its middle;
// y = 0 that edge's face, which the hub's sheet lies against, +y toward the
// melted ends of the tabs, so the plate and the hub's body are at -y; z = 0 the
// plate's underside.
//
// One print, standing on its back edge with the tabs up, no supports:
// part = "print". The tabs are in the middle of the edge's height, so lying
// flat they would need supports.
//
// Needs cad-cam-models (proj/CAD/gears) next to robot-projects, for the LEGO
// fits (scad/lego.scad).
//
// part: "frame" (as it lies) | "print" | "hub_sheet" | "hub_body" | "pins" | "none"

include <../../../../CAD/gears/scad/lego.scad>

/* [What to make] */
part = "print"; // [frame, print, hub_sheet, hub_body, pins, none]

/* [Measured] */
// The hub's slots, Eric, 2026-11-05 (carvera/design/usb-hub-rack)
slot_l = 10;        // slot, end to end, along its row
slot_w = 3.6;       // slot, across
slot_pitch = 20;    // along a row, three slots
row_gap = 80;       // between the two rows
sheet_t = 2;        // the hub's bottom sheet (his estimate)

/* [Guessed] */
// The hub's outline, scaled from his photo for the Carvera rack
hub_sheet = [63, 86.6];     // along the edge, up
hub_body = [66, 73, 25];    // along the edge, up, out from the sheet
slot_in = 3.3;              // slot centres, in from the sheet's ends
// With the body resting on the plate, these two guesses set the tabs' height
// on the edge: the ear is (86.6 - 73) / 2 = 6.8 long, its slots 3.5 below the
// body. MEASURE the body's end to the slots' middle before printing.

/* [Our picks] */
cells = [9, 5];         // the plate, holes along the tab edge and back from it (both odd, as his plates are)
tab_clr = 0.2;          // tab to slot, each side (the Carvera rack's hooks fitted with this)
tab_over = 3;           // tab beyond the hub's sheet, to melt down
tab_chamfer = 0.5;
// Pin holes in the row along the tab edge: only its end cells, so the tabs
// stand on solid plastic, as on the first hub frame
edge_hole_cols = [-32, 32];

/* [Hidden] */
$fn = 64;
e = 0.01;
u = pd_unit;                        // 8
t = pd_cell;                        // 7.6: the plate's thickness
L = cells.x * u - 2 * pd_edge;      // 71.6 along the tab edge
D = cells.y * u - 2 * pd_edge;      // 39.6 back from it
cols = [for (i = [-(cells.x - 1) / 2 : (cells.x - 1) / 2]) i * u];
function cy(j) = -t / 2 - j * u;    // centre of row j; j = 0 is along the tab edge
tab = [slot_l - 2 * tab_clr, sheet_t + tab_over, slot_w - 2 * tab_clr];   // along the edge, out, up
tab_x = [-slot_pitch, 0, slot_pitch];
ear = (hub_sheet.y - hub_body.y) / 2;   // the sheet beyond the body's end: 6.8
sheet_z0 = t - ear;                 // the sheet's lower end; the body's end is on the plate's top
tab_z = sheet_z0 + slot_in;         // 4.1

echo(size = [L, D + tab.y, t], tab = tab, slot_row_z = tab_z, sheet_from_underside = sheet_z0,
     n_holes = len(cols) * (cells.y - 1) + len(edge_hole_cols));
assert(tab_z - tab.z / 2 >= 0.8 && tab_z + tab.z / 2 <= t - 0.8, "the tabs are not within the edge's height");
assert(hub_body.z <= D, "the hub's body overhangs the plate's back");
assert(max(tab_x) + slot_l / 2 < L / 2, "a slot is off the edge");
assert(sheet_z0 >= 0, "the hub's sheet goes below the plate's underside");
for (h = edge_hole_cols, x = tab_x)
    assert(abs(h - x) > pd_cb_r + tab.x / 2 + 1.5, "a pin hole is too close to a tab");

module obround(l, w) hull() for (s = [-1, 1]) translate([s * (l - w) / 2, 0]) circle(d = w);
// pin hole, down through the plate; it prints lying, so no taper
module hole(x, y) translate([x, y, 0]) pd_pin_hole(t, taper = false);

module frame() {
    difference() {
        union() {
            translate([-L / 2, -D, 0]) cube([L, D, t]);   // square corners: the back edge is the bed
            // tabs, out of the edge through the slots of the hub's ear
            for (x = tab_x) translate([x, -e, tab_z]) rotate([-90, 0, 0]) hull() {
                linear_extrude(tab.y - tab_chamfer) obround(tab.x, tab.z);
                linear_extrude(tab.y) obround(tab.x - 2 * tab_chamfer, tab.z - 2 * tab_chamfer);
            }
        }
        for (x = edge_hole_cols) hole(x, cy(0));
        for (x = cols, j = [1 : cells.y - 1]) hole(x, cy(j));
    }
}

// ---- Not printed, for the viewer ----

// The hub's bottom sheet with its six slots, standing against the edge, the body's side toward the plate
module hub_sheet() translate([0, sheet_t, sheet_z0 + hub_sheet.y / 2]) rotate([90, 0, 0]) linear_extrude(sheet_t) difference() {
    offset(2) offset(-2) square(hub_sheet, center = true);
    for (s = [-1, 1], x = tab_x) translate([x, s * row_gap / 2]) obround(slot_l, slot_w);
}
// Its body: size a guess. The ports are on its two faces at +-x
module hub_body() translate([-hub_body.x / 2, -hub_body.z, t])
    cube([hub_body.x, hub_body.z, hub_body.y]);
// 2L pins down into a plate, at the four corners, as plain cylinders
module pins() for (x = edge_hole_cols, j = [0, cells.y - 1])
    translate([x, cy(j), -u]) cylinder(d = 4.8, h = 2 * u - 0.4);

if (part == "frame") frame();
// long way along y: on an A1 the bed moves in y, and the part is only 7.6 thick the other way
else if (part == "print") rotate([0, 0, 90]) translate([0, 0, D]) rotate([90, 0, 0]) frame();
else if (part == "hub_sheet") hub_sheet();
else if (part == "hub_body") hub_body();
else if (part == "pins") pins();
