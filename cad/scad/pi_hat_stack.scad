// Minotaur Pi hat: printed spacer and legs, with the two milled boards.
// Frame: 0,0 is the Pi's SD-card corner on the GPIO edge, x toward the USB jacks, y toward the GPIO side, z = 0 on the Pi's top face.
include <pi_hat_data.scad>
part = "none";      // [none, spacer, legs]  print files, as they stand on the bed
$fn = 48; eps = 0.01;
/* [Measured] */
pi_size = [85, 56, 1.4]; pi_hole = 2.7;          // Raspberry Pi drawing
/* [Guessed] typical parts: measure one of each */
pi_base = 2.5; pi_sock = 8.5; clip = 2.5; pin_len = 11.6;
screw_head = 5.0;                                // the Pi's M2.5 screw heads
/* [Our picks] */
board_t = 1.6; gap = 5; raise = 3;
leg_d = 6.8; cup_d = screw_head + 0.4; cup_h = 2.6; pilot_d = 2.7; m3_clear = 3.4;
z_low = pi_base + pi_sock + raise; z_gap = z_low + board_t; z_top = z_gap + gap; z_up = z_top + board_t;
echo(z_low = z_low, z_top = z_top, above_top_board = z_up, screw = "M3 x 16", into_leg = z_low - (z_up - 16));
assert(z_low - (z_up - 16) > 6, "screw barely reaches the leg"); assert(z_up - 16 > cup_h + 1, "screw reaches the Pi's screw");

module box2(b, z, h) translate([b[0], b[1], z]) cube([b[2] - b[0], b[3] - b[1], h]);
module blank(z) difference() {
    translate([edge[0].x, edge[0].y, z]) cube([edge[1].x - edge[0].x, edge[1].y - edge[0].y, board_t]);
    for (p = pegs) translate([p.x, p.y, z - 1]) cylinder(d = 3.2, h = 4);
    for (p = pins) translate([p.x, p.y, z - 1]) cylinder(d = 1, h = 4, $fn = 12);
}
module copper(l, z) translate([0, 0, z - 0.15]) linear_extrude(0.15) {
    for (t = tracks) if (t[0] == l) hull() { translate([t[1], t[2]]) circle(d = t[5], $fn = 10); translate([t[3], t[4]]) circle(d = t[5], $fn = 10); }
    for (p = pads) if (p[0] == l) polygon(p[1]);
    for (p = pins) translate(p) circle(d = 1.9, $fn = 20);
}
module spacer(z = 0) difference() {
    translate([0, 0, z]) intersection() {
        union() {
            for (p = pegs) translate([p.x, p.y, 0]) cylinder(r = boss_r, h = gap);
            for (p = posts) translate([p.x, p.y, 0]) cylinder(d = rib_w, h = gap);
            for (r = ribs) hull() for (e = r) translate([e.x, e.y, 0]) cylinder(d = rib_w, h = web_t);
        }
        translate([edge[0].x, edge[0].y, -1]) cube([edge[1].x - edge[0].x, edge[1].y - edge[0].y, gap + 2]);
    }
    for (p = pegs) translate([p.x, p.y, z - 1]) cylinder(d = m3_clear, h = gap + 2);
}
// One leg stands on each corner of the Pi. The cup drops over the Pi's own screw head, so it can't slide, and lifts straight off.
module leg() difference() {
    cylinder(d = leg_d, h = z_low);
    translate([0, 0, -eps]) cylinder(d = cup_d, h = cup_h);
    translate([0, 0, cup_h - 2 * eps]) cylinder(d1 = cup_d, d2 = pilot_d, h = 1.35);       // cone, so it prints without support
    translate([0, 0, z_low - 9]) cylinder(d = pilot_d, h = 10);
}
module legs() for (i = [0:3]) translate([pegs[i].x, pegs[i].y, 0]) difference() {
    leg();
    if (i == 2) translate([3.0, -10, -eps]) cube([10, 20, 4.5]);                         // beside the Pi's USB-C jack
}
if (part == "spacer") spacer();
if (part == "legs") for (i = [0:3]) translate([i * 12, 0, z_low]) rotate([180, 0, 0]) difference() { leg(); if (i == 2) translate([3.0, -10, -eps]) cube([10, 20, 4.5]); }
