// One named piece of the bin, in place, for the 3D viewer (see build.sh).
include <../scad/bin_bottom.scad>
piece = "shell";

// iRobot's files: x to the robot's left, y up, z forward
module irobot(f) multmatrix([[-1,0,0,0],[0,0,1,0],[0,1,0,0],[0,0,0,1]]) import(f, convexity = 10);

// The six screws. The real ones have not been measured: diameter and length are guesses.
screw_len = 10;
module screws() both() for (p = [post_side, post_mid, post_rear]) translate([p[0], p[1], p[4]]) {
    translate([0, 0, -2]) cylinder(h = 2, d = 5.4);
    translate([0, 0, -e]) cylinder(h = screw_len, d = 2.8);
}

// Raspberry Pi 3 B, nominal size (board 85 x 56, holes 3.5 from the edges).
// px runs from the SD card end to the USB end, py from the HDMI edge to the header edge.
module pi() translate([pi_holes[0].x - 3.5, pi_holes[0].y + 3.5, standoff_top]) rotate([0, 0, -90]) children();
module bx(x, y, z, sx, sy, sz) translate([x, y, z]) cube([sx, sy, sz]);
pi_t = 1.4;
module pi_board() difference() {
    linear_extrude(pi_t) offset(3) offset(-3) square([85, 56]);
    for (x = [3.5, 61.5], y = [3.5, 52.5]) translate([x, y, -1]) cylinder(h = 4, d = 2.7);
}
module pi_ports() {
    bx(65.5, 2.3, pi_t, 21.3, 15.9, 13.5);                             // Ethernet
    for (y = [29, 47]) bx(69.5, y - 6.6, pi_t, 17.7, 13.2, 15.6);      // USB
    bx(24.5, -1.5, pi_t, 15, 11.5, 6.5);                               // HDMI
    bx(6.85, -1.5, pi_t, 7.5, 5.6, 2.7);                               // power
}
module pi_header() bx(7.1, 50, pi_t, 50.8, 5, 8.5);
module pi_chips() { bx(19, 23.5, pi_t, 14, 14, 1.2); bx(50.3, -2.5, pi_t, 6.5, 15, 6); bx(45, 1, pi_t, 3, 22, 5.5); }

if      (piece == "shell")     shell();
else if (piece == "long_shell") long_shell();
else if (piece == "addon")     addon();
else if (piece == "addon_clash") intersection() { addon(); shell(); }   // must come out empty
else if (piece == "standoffs") for (p = pi_holes) standoff(p);
else if (piece == "arduino")   for (p = arduino_holes) standoff(p);
else if (piece == "caster")    difference() { caster_solid(); caster_hollow(); }
else if (piece == "screws")    screws();
else if (piece == "pi_board")  pi() pi_board();
else if (piece == "pi_ports")  pi() pi_ports();
else if (piece == "pi_header") pi() pi_header();
else if (piece == "pi_chips")  pi() pi_chips();
else if (piece == "latch")     irobot("../bin/c2binlatch.stl");
else if (piece == "original")  irobot("../bin/c2binbottomwithoutcaster.stl");
else if (piece == "fit_test")  fit_test();
else if (piece == "rivets")    for (p = lego_holes) rivet_post(p);
else if (piece == "lego_plate") lego_plate();
else if (piece == "long_rivets") long_rivet_posts();
else if (piece == "long_plates") long_lego_plates();
