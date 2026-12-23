// One named piece of the Pi hat stack, in place, for the 3D viewer (see build.sh).
include <../scad/pi_hat_stack.scad>
piece = "spacer";
module cyl(p, d, z0, z1) translate([p.x, p.y, z0]) cylinder(d = d, h = z1 - z0, $fn = 16);
gp = [for (i = [0:19]) for (y = [-2.23, -4.77]) [8.37 + 2.54 * i, y]];
if (piece == "spacer") spacer(z_gap);
else if (piece == "legs") legs();
else if (piece == "screws") for (p = pegs) { cyl(p, 3, z_up - 16, z_up); cyl(p, 5.5, z_up, z_up + 3); }
else if (piece == "top_board") blank(z_top);
else if (piece == "top_copper") copper(0, z_top);
else if (piece == "low_board") blank(z_low);
else if (piece == "low_copper") copper(1, z_low);
else if (piece == "pins") for (p = pins) cyl(p, .8, z_up + clip - pin_len, z_up + clip);
else if (piece == "clips") for (p = pins) translate([p.x - 1.2, p.y - 1.2, z_up]) cube([2.4, 2.4, clip]);
else if (piece == "connectors") { for (b = on_top) if (b[5] != "U1" && b[5] != "U6") box2(b, z_up, b[4]); }
else if (piece == "modules") { for (b = on_top) if (b[5] == "U1" || b[5] == "U6") { box2(b, z_up + 8.5, 1.4); translate([b[0] + 6, b[1] + 6, z_up + 9.8]) cube([b[2] - b[0] - 12, b[3] - b[1] - 9, b[4] - 9.8]); } }
else if (piece == "small_parts") for (b = under) box2(b, z_top - .15 - b[4], b[4]);
else if (piece == "pi_socket") { translate([7.1, -6.04, pi_base]) cube([50.8, 5.08, pi_sock]); for (p = gp) cyl(p, .7, z_low - raise - 1, z_up - gap - board_t + .6); }
else if (piece == "pi_board") translate([0, -pi_size.y, -pi_size.z]) difference() { cube(pi_size); for (p = pegs) translate([p.x, p.y + pi_size.y, -1]) cylinder(d = pi_hole, h = 5); }
else if (piece == "pi_parts") { translate([7.1, -6.04, 0]) cube([50.8, 5.08, pi_base]); for (y = [-10.25, -29, -47]) translate([67, y - 7.5, 0]) cube([21, 15, y > -20 ? 13.5 : 16]); translate([6.7, -57, 0]) cube([9, 7.4, 3.2]); }
else if (piece == "pi_screws") for (p = pegs) cyl(p, screw_head, 0, 2);
