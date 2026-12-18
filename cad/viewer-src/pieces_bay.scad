// Pieces for the bin bay page: what is free in the scanned robot (see build.sh).
// Robot frame as in bin_bottom.scad. Numbers from tools/align_bay_scan.py;
// the clearances are our picks.
piece = "free_space";

half_w = 101.5;        // cavity 204.5 wide at its narrowest; 0.75 clear each side
y_bin = -20.5;         // our bin's front wall
y_front = 27;          // two tabs low on the front wall start at 27.6, the wall at 31.4
z_bottom = -27.9;      // chassis bottom
z_top = 20.3;          // roof at 21.3; 1 clear
// What hangs from the roof at the robot's left front: [x, y, z] from, to
keepout = [[-86, -2.5, 1.3], [-56, 40, 40]];

if (piece == "free_space") difference() {
    translate([-half_w, y_bin, z_bottom]) cube([2 * half_w, y_front - y_bin, z_top - z_bottom]);
    translate(keepout[0]) cube(keepout[1] - keepout[0]);
}
else if (piece == "keepout") intersection() {
    translate(keepout[0]) cube(keepout[1] - keepout[0]);
    translate([-200, -200, -50]) cube([400, 200 + y_front, 50 + z_top]);
}
