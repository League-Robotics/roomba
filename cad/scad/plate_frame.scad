// Plate frame: three printed parts (left, middle, right), pinned together,
// that stand on the Create 2's faceplate and button panel and carry the
// 11 x 19 LEGO panels (39369) on 2L pins. THIRD DRAFT 2026-12-15, not printed.
//
// Eric, 2026-12-15, in order:
// - Three 19 x 11 panels side by side, the 19 side along the robot (33 x 19
//   holes), reaching just past the centre to the CLEAN button; or one panel in
//   the middle; or one turned sideways in the middle. Panels' underside 20 up.
// - Screws up from under the faceplate through the drill marks (not heat-set
//   rivets), so the parts print flat with nothing below. All the same screw.
// - Cable room under the panels (photos.home, project roomba, Cabledeck-*).
// - The button panel is flat: cross it, keeping off the SPOT/CLEAN/DOCK ring;
//   passing over SCHEDULE/CLOCK is fine. Three parts joined by LEGO pins. Also
//   screw at the robot's three body bosses behind SCHEDULE/CLOCK (spec p. 6):
//   from below like the rest, the faceplate needs a hole there anyway.
// - A completely clear cable channel, open from above, connected across the
//   bottom: the plug is unplugged and pushed down the grommet whenever the bin
//   comes out. About 30 % of the holes: islands of pin holes at the panels'
//   ends, joined by rails about 4 high.
//
// Coordinates, mm: origin at the robot's centre on the faceplate's top face,
// +x the robot's right, +y forward, +z up. The parts stand on z = 0, the
// panels' bottom face is at z = height. Same x and y as bin_bottom.scad.
//
// Every island cell is on the 8 mm lattice, a 7.6 mm cell (Part Designer's
// printed cell) with a blind pin hole from the top. The lattice has a hole on
// the robot's centreline and on y = 0, so the 33-, 19- and 11-hole widths all
// land on it centred. The parts meet at x = +-52, between lattice columns; a
// horizontal 2L pin joins each pair of island cells that face across it.
//
// Needs cad-cam-models (proj/CAD/gears) next to robot-projects, for the LEGO
// fits (scad/lego.scad) and the panel model (scad/robot_plate.scad).
// Check with cad/tools/check_plate_frame.py after any change.

include <../../../../CAD/gears/scad/lego.scad>
use <../../../../CAD/gears/scad/robot_plate.scad>
include <faceplate_data.scad>

/* [What to make] */
// One part as mounted (each prints as it stands), all three, or none (for include)
part = "all"; // [all, left, middle, right, none]

/* [Measured] */
// Eric's screws, 2026-12-15: #4 x 3/8 self-tapping. Inches: across the
// threads 0.12, shank 0.1, 0.38 long
screw_thread_d = 0.12 * 25.4;    // 3.05
screw_root_d   = 0.10 * 25.4;    // 2.54
screw_len      = 0.38 * 25.4;    // 9.65, head to tip
plug_h = 13;                     // serial plug's top above the faceplate (Eric, 2026-12-15)

/* [From iRobot] */
// Faceplate drill marks (Open Interface spec p. 5). Eric measured the two outer
// marks at y = 0 as 223 apart on the robot (2026-12-15): the spec's 222.94, so these
// numbers, not the PDF template's (drawn 0.8 % small)
marks = [[ 111.47, 0], [-111.47, 0], [ 111.47, -69.85], [-111.47, -69.85],
         [ 89.24, -44.45], [-89.24, -44.45], [ 89.24, -69.85], [-89.24, -69.85],
         [ 89.24, -95.25], [-89.24, -95.25]];
// The robot's own screw bosses under the faceplate behind SCHEDULE/CLOCK (spec p. 6)
body_screws = [[51.82, -66], [-51.82, -66], [0, -78]];
// The faceplate's round opening for the button panel (template: r 76; spec p. 6: dia. 152.92)
button_r = 76;
// The 1/2" serial-port hole (template)
serial_at = [87.22, -7.65];
serial_hole_d = 14;

/* [From the photos (Cabledeck-20261215-103501, fitted to the drill marks, +-1; the
   button panel stands a little proud, so +-2 there)] */
grommet_at = [46.5, -100.4];     // right safe area: grommet, outer dia. 28, hole 19
grommet_d  = 28;
left_hole_at = [-75.4, -97.8];   // left safe area: plain hole, dia. 25
left_hole_d  = 25;
ring_r = 28;                     // SPOT / CLEAN / DOCK: the silver ring, centred
slot_r = [53, 65];               // SCHEDULE / CLOCK: an arc behind the ring, out to x = +-35
slot_x = 35;
// The left hole has cut into the mark at (-89.24, -95.25): no screw there
marks_used = [for (m = marks) if (norm(m - left_hole_at) > left_hole_d / 2 + 4) m];

/* [Guessed] */
faceplate_t = 2.5;               // faceplate thickness, for the screws in the viewer
serial_clear = 12;               // keep the frame this far from the serial hole's centre (plug body)

/* [Our picks] */
height = 20;                     // Eric, 2026-12-15: 20 (not the 15 he said first); 7 over the plug
ring_clear = ring_r + 5;         // keep the frame this far from the centre: the buttons stay free
boss_d = 9;                      // around each screw
pilot_d = 2.5;                   // printed pilot for the #4 screw (prints about 2.3); raise if it splits
pilot_depth = 10;                // from the bottom; the screw goes in about 7
pin_depth = pd_unit;             // 8, half a 2L pin; leaves 2 mm between pin hole and pilot
rail_h = 4;                      // Eric: low paths, about 4 high, join the islands
rail_w = 6;
slot_relief = 1.5;               // the underside is cut back this much over SCHEDULE/CLOCK
link_z = 6;                      // height of the horizontal pins that join the parts
// The cable channel: open from above, nothing taller than a rail across it, so
// the plug can be lifted out and pushed down the grommet (Eric: the cable is
// unplugged and pulled through whenever the bin comes out). Centre line from
// the serial hole to the grommet, and its full width.
channel = [serial_at, [75, -25], [75, -84], grommet_at];
channel_w = 17;                  // plug dia. 12.5 (photo) and 2 each side
// Panels' front edge (the 19-hole side). y = 12 puts the front row of holes at
// y = 8, just in front of the centre (Eric: "a little bit above the middle line")
plate_front = 12;

/* [Hidden] */
$fn = 48;
e = 0.01;
u = pd_unit;                     // 8
cell = pd_cell;                  // 7.6

// All screws are the same: #4 up from under the faceplate into a pilot. At the
// drill marks, and over the robot's three body bosses behind SCHEDULE/CLOCK
// (Eric: the faceplate needs a hole there anyway; the screw does not go into
// the boss).
screw_points = concat(marks_used, body_screws);

// ---- Islands and rails ----
// Islands: groups of lattice cells, full height, a pin hole in each, at the
// screws, at the joints between the parts and under the front and rear ends of
// every panel arrangement. Rails: 4 mm high, along lattice lines, joining a
// part's islands; they may cross the cable channel. Chosen from the map of
// cells that fit (check_plate_frame.py prints it).
// Written for the right half (x > 0); the left half is the mirror image,
// except where the cable holes differ.

middle_islands_half = [
    [[40, 8], [48, 8], [40, 0], [48, 0]],          // front ends; joint with the side
    [[40, -40], [48, -40], [40, -48], [48, -48]],  // joint with the side
    [[40, -72], [48, -72], [48, -64]],             // screw at the body boss (51.82, -66)
    [[24, -112], [24, -120], [32, -120]],          // rear ends
];
middle_islands_centre = [
    [[-8, -72], [0, -72], [8, -72], [0, -80]],     // screw at the body boss (0, -78)
];
middle_rails_half = [
    [[40, 0], [40, -40]],
    [[ 0, -40], [40, -40]],                        // across, in front of SCHEDULE/CLOCK
    [[48, -48], [48, -64]],
    [[ 8, -72], [40, -72]],                        // across, behind them
    [[ 0, -80], [ 0, -112]],
    [[ 0, -112], [24, -112]],
];
side_islands_right = [
    [[56, 8], [64, 8], [56, 0], [64, 0]],          // front; joint with the middle
    [[104, 8], [112, 8], [104, 0], [112, 0]],      // front, screw (111.47, 0)
    [[56, -40], [56, -48]],                        // joint with the middle
    [[88, -40], [96, -40], [88, -48], [96, -48]],  // screw (89.24, -44.45)
    [[88, -64], [88, -72], [96, -72], [104, -72], [112, -72], [112, -64]],   // screws at y -69.85
];
side_rails_right = [
    [[64, 8], [104, 8]],
    [[112, 0], [112, -64]],
    [[56, 0], [56, -40]],
    [[56, -48], [88, -48]],                        // across the cable channel
    [[96, -48], [96, -72]],
];
right_only_islands = [[[88, -88], [96, -88], [88, -96], [96, -96]]];   // screw (89.24, -95.25)
right_only_rails = [[[88, -72], [88, -88]]];
left_only_islands = [[[-96, -80], [-104, -80], [-96, -88], [-104, -88]]];   // rear end; no mark here
left_only_rails = [[[-96, -72], [-96, -80]]];

mx = function (p) [-p.x, p.y];
mirror_cells = function (l) [for (g = l) [for (c = g) mx(c)]];
part_names = ["middle", "left", "right"];
islands = [
    concat(middle_islands_half, mirror_cells(middle_islands_half), middle_islands_centre),
    concat(mirror_cells(side_islands_right), left_only_islands),
    concat(side_islands_right, right_only_islands)];
rails = [
    concat(middle_rails_half, mirror_cells(middle_rails_half)),
    concat(mirror_cells(side_rails_right), left_only_rails),
    concat(side_rails_right, right_only_rails)];
function idx(name) = search([name], part_names)[0];
function cells_in(name) = [for (g = islands[idx(name)]) each g];
function rails_in(name) = rails[idx(name)];
function screws_in(name) = [for (m = screw_points)
    if (name == "right" ? m.x > 52 : name == "left" ? m.x < -52 : abs(m.x) <= 52) m];

// a pin joins the parts wherever a middle island cell has a side island cell
// next to it: [side (+1 right, -1 left), x of the joint, y]
function has(l, p) = len([for (d = l) if (norm(d - p) < e) d]) > 0;
links = [for (s = [1, -1], c = cells_in("middle"))
         if (has(cells_in(s > 0 ? "right" : "left"), [c.x + s * u, c.y])) [s, c.x + s * u / 2, c.y]];

for (n = part_names, c = cells_in(n))
    assert(abs(c.x / u - round(c.x / u)) < e && abs(c.y / u - round(c.y / u)) < e, str("off the lattice: ", c));
for (c = cells_in("left")) assert(c.x < 0 && !has(cells_in("middle"), c), str("left cell: ", c));
for (c = cells_in("right")) assert(c.x > 0 && !has(cells_in("middle"), c), str("right cell: ", c));
assert(pin_depth + 2 <= height - pilot_depth, "pin holes and screw pilots meet");
assert(plug_h + rail_h <= height, "panels too low for the serial plug over a rail");
assert(len(links) >= 8, "each side needs four pins to the middle");
assert(len([for (n = part_names) each screws_in(n)]) == len(screw_points), "a screw in no part");
echo(cells_middle = cells_in("middle"), cells_left = cells_in("left"), cells_right = cells_in("right"));
echo(links = links);
echo(n_cells = [for (n = part_names) len(cells_in(n))], n_screws = [for (n = part_names) len(screws_in(n))]);

// ---- One part ----

module islands2d(name) union() {
    offset(delta = -pd_edge) union() for (c = cells_in(name)) translate(c) square(u + e, center = true);
    for (m = screws_in(name)) translate(m) circle(d = boss_d);
}
module rails2d(name) for (r = rails_in(name)) hull() for (p = r) translate(p) square(rail_w, center = true);

// SCHEDULE/CLOCK: the arc behind the ring, with 2 mm to spare
module slot2d() intersection() {
    difference() { circle(r = slot_r[1] + 2, $fn = 128); circle(r = slot_r[0] - 2, $fn = 128); }
    translate([-slot_x - 2, -100]) square([2 * slot_x + 4, 100 - 30]);
}

module frame_part(name) difference() {
    union() {
        linear_extrude(height) islands2d(name);
        linear_extrude(rail_h) rails2d(name);
    }
    // LEGO pin holes from the top: Part Designer's printed fit, half a 2L pin deep
    for (c = cells_in(name)) translate([c.x, c.y, height]) mirror([0, 0, 1]) pd_blind_pin_hole(pin_depth);
    // screw pilots from the bottom, with a small lead-in
    for (m = screws_in(name)) translate(m) {
        translate([0, 0, -1]) cylinder(h = pilot_depth + 1, d = pilot_d);
        translate([0, 0, -e]) cylinder(h = 0.6, d1 = pilot_d + 1, d2 = pilot_d);
    }
    // pass over SCHEDULE/CLOCK without pressing them
    translate([0, 0, -1]) linear_extrude(1 + slot_relief) slot2d();
    // horizontal pins at the joints: into the middle from its end faces, into the sides from theirs
    for (l = links) {
        s = l[0];
        if (name == "middle")
            translate([l[1] - s * pd_edge, l[2], link_z]) rotate([0, -s * 90, 0]) pd_blind_pin_hole(pin_depth, taper = false);
        if ((name == "right" && s > 0) || (name == "left" && s < 0))
            translate([l[1] + s * pd_edge, l[2], link_z]) rotate([0, s * 90, 0]) pd_blind_pin_hole(pin_depth, taper = false);
    }
}

module frame() for (n = part_names) frame_part(n);

// The channel's footprint, for the checks and the viewer
module channel2d() for (i = [0 : len(channel) - 2]) hull() for (p = [channel[i], channel[i + 1]]) translate(p) circle(d = channel_w);

// ---- Things that are not printed, for the viewer ----

module faceplate() translate([0, 0, -faceplate_t]) linear_extrude(faceplate_t) difference() {
    polygon(faceplate_outline);
    for (m = screw_points) translate(m) circle(d = 3.5);
    translate(serial_at) circle(d = serial_hole_d);
    translate(grommet_at) circle(d = 19);
    translate(left_hole_at) circle(d = left_hole_d);
}

// Button panel in the round opening, its top taken as flush with the
// faceplate (Eric: flat). The buttons' heights are guesses.
module button_panel() translate([0, 0, -faceplate_t]) cylinder(h = faceplate_t, r = button_r - 0.5, $fn = 128);
module buttons() {
    cylinder(h = 1.5, r = ring_r, $fn = 96);                                    // SPOT, CLEAN, DOCK
    linear_extrude(0.8) slot2d_exact();
    mirror([0, 1, 0]) linear_extrude(0.8) slot2d_exact();                          // DAY, HOUR, MINUTE
}
module slot2d_exact() intersection() {
    difference() { circle(r = slot_r[1], $fn = 128); circle(r = slot_r[0], $fn = 128); }
    translate([-slot_x, -100]) square([2 * slot_x, 100 - 40]);
}

module grommet() translate([grommet_at.x, grommet_at.y, -faceplate_t]) difference() {
    cylinder(h = faceplate_t + 2.5, d = grommet_d);
    translate([0, 0, -1]) cylinder(h = 10, d = 19);
}

// #4 x 3/8 from below, all the same; head size a guess
module screws() for (m = screw_points) translate([m.x, m.y, -faceplate_t]) {
    translate([0, 0, -2]) cylinder(h = 2, d = 5.5);
    cylinder(h = screw_len - 2 + e, d = screw_thread_d);
}

// 2L pins at the joints, drawn as plain cylinders
module link_pins() for (l = links) translate([l[1], l[2], link_z]) rotate([0, 90, 0]) cylinder(h = 2 * u - 0.4, d = 4.8, center = true);

// Right-angle mini-DIN plug in the serial port, its boot along the channel:
// height measured, the rest guessed from the photo
boot_dir = (channel[1] - serial_at) / norm(channel[1] - serial_at);
boot_l = 16;
module serial_plug() translate([serial_at.x, serial_at.y, 0]) {
    cylinder(h = plug_h, d = 12.5);
    translate([0, 0, plug_h - 5]) rotate([0, 0, atan2(boot_dir.y, boot_dir.x)]) rotate([0, 90, 0]) cylinder(h = boot_l, d = 9);
}

// The cable, from the plug along the channel over the rails, down the grommet
cable_path = [[serial_at.x + boot_l * boot_dir.x, serial_at.y + boot_l * boot_dir.y, plug_h - 5],
              [75, -32, rail_h + 2.5], [75, -82, rail_h + 2.5], [58, -93, rail_h + 2.5],
              [50, -98, 3], [grommet_at.x, grommet_at.y, -12]];
module channel_floor() translate([0, 0, 0.05]) linear_extrude(0.1) channel2d();
module cable() for (i = [0 : len(cable_path) - 2])
    hull() for (p = [cable_path[i], cable_path[i + 1]]) translate(p) sphere(d = 4.5, $fn = 16);

// LEGO 39369 panel, 11 x 19, from cad-cam-models. robot_plate(): x across
// (centred), y back from the front edge, z up from its bottom face.
module panel(x, front) translate([x, front, height]) mirror([0, 1, 0]) robot_plate("none");
// Turned sideways, centred on the robot's centreline, the 11 rows centred at y = yc
module panel_sideways(yc) translate([0, yc, height]) rotate([0, 0, 90]) translate([0, -19 * u / 2, 0]) robot_plate("none");

module panels_three() for (x = [-11 * u, 0, 11 * u]) panel(x, plate_front);
module panel_middle() panel(0, plate_front);
module panel_sideways_front() panel_sideways(plate_front - 11 * u / 2);   // rows 8 .. -72
module panel_sideways_rear() panel_sideways(-88);                         // rows -48 .. -128

if (part == "all") frame();
else if (part != "none") frame_part(part);
