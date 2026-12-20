// Create 2 bin bottom: our own parametric version of iRobot's C600 bin bottom.
//
// Rebuilt from the dimensions in ../bin/c2binbottomwithoutcaster.stp
// (iRobot, Thingiverse 687854, CC BY-SA); this file is CC BY-SA too.
//
// Coordinates, mm: origin at the robot's centre, +x right, +y forward, +z up.
// z = 0 is the split between the bin's top and bottom halves, so this part
// lies between z = -29 and z = 0.  (iRobot's files: x = -x here, y = z, z = y.)

/* [What to make] */
// "bin" is the real part; "fit_test" is only the top 9 mm, to check the fit;
// "addon" is a small tray for the cleaning-head space that hooks onto a short bin
part = "bin"; // [bin, fit_test, addon, none]
// Long bin: reaches on into the empty cleaning-head space and hooks onto the robot
long = false;
// Standoffs on the floor
electronics = "pi"; // [pi, pi_arduino, original, lego, none]
// Rear caster housing
caster = false;

/* [Printing] */
// Added to the radius of every screw hole, socket and recess
hole_comp = 0;
// Thin skin closing the roof of each screw recess so it bridges cleanly;
// push the screw through it. 0 = leave it out
bridge_skin = 0.25;
// Standoff pilot hole, dia. 2.05 = M2.5 cut straight into the plastic
pilot_d = 2.05;

/* [Lego plate] */
// The plate, in holes (always odd): across the bin, front to back
lego_n = [19, 11];
// Plate thickness without studs (Lego: 3.2)
lego_t = 3.2;
// Rivet post diameter (Lego holes are 4.8). Was 4.5: hard to get a plate onto posts
// that are a little out of line. 4 is Eric's number (2026-12-18)
rivet_d = 4;
// How far each post stands above the plate, to melt over
rivet_out = 11;

/* [Long bin] */
// Eric, 2026-12-18: the add-on printed with its end at 29.6, taped tight to a bin and
// seated, stood 3.5 mm short of the ridge on the bay's front wall (his first number, 4, was looser tape).
bay_gap = 3.5;
// Our pick: stay 0.7 from that ridge, as the first print did (by the scan) and seated
ridge_gap = 0.7;
// Outside of the end wall
end_y = 29.6 + bay_gap - ridge_gap;
// Bottom edge of the end wall, a toe: the bay's edge is 1.0 past the ridge (scan: edge 31.3,
// ridge 30.3), so this closes the gap seen from below. Only toe_h high: it stays below the chassis
toe_y = end_y + ridge_gap + 1.0;
toe_h = 1.1;
// Gap above and below the robot's two tabs, in the end wall's pockets
tab_gap = [0.6, 1.2];
// The long bin's plates (Eric, 2026-12-18): two, side by side, turned so each is
// 11 holes across and 19 front to back
long_lego_n = [11, 19];
long_lego_count = 2;
// How far they sit above the floor. 0: flat on it (Eric, 2026-12-18)
long_lego_lift = 0;
// Radius of the floor's rear edge, inside. iRobot's is 143.55, and the plates' rear corners
// would be 9 mm past it, so the long bin's back wall is steeper below the lip (Eric,
// 2026-12-18: "change the slope"). 155 is our pick: 1.4 clear of the corners
long_floor_r = 155;
// Rear edge of the plates. Our pick: the middle of the room they have, front to back
long_lego_y0 = -126.1;
// Shoulder under each plate, diameter (only if they are lifted)
shoulder_d = 8;
// Height of a rib where iRobot's front wall was, above the floor. 0: the plates lie there
rib_h = 0;

/* [Hidden] */
$fn = 64;
fn_big = 360;
e = 0.01;

// ---- Read from iRobot's STEP file: keep these, they make the part fit ----

z_bottom = -29;
z_floor  = -26.5;          // inside floor
t1 = tan(1);               // 1 degree mould draft, on every wall

corner   = [96.84, -26];   // centre of the two front corner radii
r_out    = 5.54;           // corner radius at z = 0, outside
r_in     = 3.71;           // same, inside

// Rear wall and lip: [radius from robot centre, z]
rear_outer = [[0, z_bottom], [144.22, z_bottom], [160.99, -19.32],
              [161.98, -18.68], [162.85, -17.97], [163.6, -17.18],
              [164.2, -16.3], [164.65, -15.33], [164.91, -14.25],
              [162.45, -14.25], [161.96, 0], [0, 0]];
rear_inner = [[0, z_floor], [143.55, z_floor], [159.92, -17.05],
              [160.21, 0], [160.21, 1], [0, 1]];
// The long bin's: the same from the lip up, steeper below it. The floor's edge moves out
// by the same amount inside and outside, so the wall is 2.2 thick instead of 1.4
long_out = long_floor_r - 143.55;
rear_outer_long = [for (i = [0:len(rear_outer) - 1]) i == 1 ? rear_outer[1] + [long_out, 0] : rear_outer[i]];
rear_inner_long = [for (i = [0:len(rear_inner) - 1]) i == 1 ? rear_inner[1] + [long_out, 0] : rear_inner[i]];
$long_wall = false;                    // set inside long_shell()
function rear_out() = $long_wall ? rear_outer_long : rear_outer;
function rear_in()  = $long_wall ? rear_inner_long : rear_inner;

// Screws that hold the two halves together, from below (mirrored in x).
// [x, y, post r at z=0, recess r at z=0, z of recess roof]
post_side = [99, -94,      4.33, 2.83, -1.5];
post_mid  = [97, -122,     4.50, 2.83, -1.5];
post_rear = [57, -145.214, 4.50, 2.83, -8.5];
screw_r   = 1.5;
socket_z  = -7;            // rear posts: socket for the top half's pegs
socket_r  = 3.25;

// Openings in the front wall and the right side: [from, to, z of the sill]
front_gaps = [[-59.32, -45.32, -19], [-87.82, -76.82, -19], [50.03, 88.47, -20.5]];
side_gap   = [-78.75, -57.75, -24];

// ---- Our picks: what stands on the floor (heights and Pi position are iRobot's) ----

standoff_top = -19.84;
standoff_r   = 3.05;
// Raspberry Pi B+, 2, 3, 4: 58 x 49 hole pattern
pi_holes      = [[19, -46.75], [68, -46.75], [19, -104.75], [68, -104.75]];
arduino_holes = [[-39.38, -41.63], [-87.63, -40.38], [-82.57, -92.38], [-54.57, -92.38]];
pi_old_holes  = [[45, -32.5], [78.25, -32.5], [70.5, -87]];

standoffs = electronics == "pi"         ? pi_holes
          : electronics == "pi_arduino" ? concat(pi_holes, arduino_holes)
          : electronics == "original"   ? concat(pi_old_holes, arduino_holes)
          : [];

caster_at = [0, -115];

// Lego plate: holes on an 8 mm grid, half a pitch in from each edge; no studs.
// Centred across the bin and front to back
// between the front wall (y = -23) and the rear wall at the plate's corners
lego_pitch = 8;
lego_size  = lego_n * lego_pitch;
lego_x0    = -lego_size.x / 2;
lego_back  = -sqrt(pow(143.5, 2) - pow(lego_size.x / 2, 2));   // inner rear wall at the plate's corners
lego_y0    = (-23 + lego_back) / 2 - lego_size.y / 2;
function lego_hole(i, j) = [lego_x0 + lego_pitch * (i + 0.5), lego_y0 + lego_pitch * (j + 0.5)];
lego_holes = [for (i = [0, lego_n.x - 1], j = [0, lego_n.y - 1]) lego_hole(i, j)];   // the corners

module rivet_post(p) translate([p.x, p.y, z_floor - 1])
    cylinder(h = 1 + lego_t + rivet_out, d = rivet_d);

// The plate itself, for the viewer and the fit check (not printed)
module lego_plate() difference() {
    translate([lego_x0, lego_y0, z_floor]) cube([lego_size.x, lego_size.y, lego_t]);
    for (i = [0:lego_n.x - 1], j = [0:lego_n.y - 1])
        translate([lego_hole(i, j).x, lego_hole(i, j).y, z_floor - 1]) cylinder(h = 10, d = 4.8, $fn = 24);
}

// Long bin: the plates meet on the centre line. Six posts each: the corners and
// mid-length (Eric, 2026-12-18), to make floor and plates one stiff piece
long_lego_size = long_lego_n * lego_pitch;
function long_lego_x0(k) = (k - long_lego_count / 2) * long_lego_size.x;
function long_lego_hole(k, i, j) = [long_lego_x0(k) + lego_pitch * (i + 0.5), long_lego_y0 + lego_pitch * (j + 0.5)];
// The plate's edge holes alternate, upright then sideways: the one in the middle of the long
// side is sideways and takes no post (Eric, 2026-12-18, from the first print). So the middle
// posts are one hole in from the edge (our pick of his three: up one, down one, in one)
long_lego_mid = (long_lego_n.y - 1) / 2;
long_lego_holes = concat(
    [for (k = [0:long_lego_count - 1], i = [0, long_lego_n.x - 1], j = [0, long_lego_n.y - 1]) long_lego_hole(k, i, j)],
    [for (k = [0:long_lego_count - 1], i = [1, long_lego_n.x - 2]) long_lego_hole(k, i, long_lego_mid)]);
long_lego_z = z_floor + long_lego_lift;

module long_rivet_post(p) translate([p.x, p.y, z_floor - 1]) {
    if (long_lego_lift > 0) cylinder(h = 1 + long_lego_lift, d = shoulder_d);
    cylinder(h = 1 + long_lego_lift + lego_t + rivet_out, d = rivet_d);
}
module long_rivet_posts() intersection() {
    for (p = long_lego_holes) long_rivet_post(p);
    union() { rotate_extrude($fn = fn_big) polygon(rear_outer_long); translate([-200, -100, z_bottom]) cube([400, 200, 100]); }   // nothing through the back wall
}
module long_lego_plates() for (k = [0:long_lego_count - 1]) difference() {
    translate([long_lego_x0(k), long_lego_y0, long_lego_z]) cube([long_lego_size.x, long_lego_size.y, lego_t]);
    for (i = [0:long_lego_n.x - 1], j = [0:long_lego_n.y - 1])
        translate([long_lego_hole(k, i, j).x, long_lego_hole(k, i, j).y, long_lego_z - 1]) cylinder(h = 10, d = 4.8, $fn = 24);
}

// ---- helpers ----

module both() { children(); mirror([1, 0, 0]) children(); }

// A convex 2D shape drawn at z = 0, offset by `grow` mm per mm going down
module drafted(z0, z1, grow) {
    hull() for (z = [z0, z1])
        translate([0, 0, z - (z == z1 ? e : 0)]) linear_extrude(e)
            offset(delta = -z * grow) children();
}

// Vertical cone, radius r0 at z = 0, growing `grow` mm per mm going down
module post(x, y, r0, z0, z1, grow = t1)
    translate([x, y, z0]) cylinder(h = z1 - z0, r1 = r0 - z0 * grow, r2 = r0 - z1 * grow);

module revolve(profile) rotate_extrude($fn = fn_big) polygon(profile);

// ---- outside ----

module outside() {
    intersection() {                                    // the box
        union() {
            drafted(z_bottom, 0, t1) hull() both() {
                translate(corner) circle(r_out);
                translate([corner.x, -95]) square([r_out, 1]);
            }
            // behind the side posts the right wall steps in by 0.35
            drafted(z_bottom, 0, t1) translate([-102.38, -140]) square([204.41, 50]);
        }
        revolve(rear_out());
    }
    intersection() {                                    // rear wall and lip
        difference() { revolve(rear_out()); revolve(rear_in()); }
        translate([0, 0, z_bottom]) linear_extrude(-z_bottom) both()
            polygon([[0, -100], [94.0, -100], [207.4, -217.4], [0, -300]]);   // ends cut along a radius
        wing_tops();
    }
}

// The lip's ends are lower than the rest, to clear the robot's body
module wing_tops()
    rotate([90, 0, 0]) linear_extrude(400) both()
        polygon([[-1, z_bottom - 1], [130, z_bottom - 1], [130, -9.7], [107.73, -9.7],
                 [103.69, -6.89], [103.57, 1], [-1, 1]]);

// ---- inside ----

module inside() intersection() {
    revolve(rear_in());
    union() {
        // front room, wall to wall
        drafted(z_bottom, 0, -t1) hull() both() {
            translate(corner) circle(r_in);
            translate([corner.x, -90.42]) square([r_in, 1]);
        }
        // rear room, between the two slanted ribs
        drafted(z_bottom, 0, -t1)
            polygon([[95.44, -80], [86.7, -180], [-86.7, -180], [-95.44, -80]]);
        both() drafted(z_bottom, 0, -t1)                // splay at the ribs' front ends
            polygon([[80, -80], [96.2, -80], [96.2, -90.3], [94.4, -91.8], [80, -91.8]]);
        // pockets between rib and side wall
        both() drafted(z_bottom, 0, -t1)
            polygon([[96.9, -90], [100.52, -90], [100.52, -140], [92.53, -140]]);
    }
}

// ---- screws ----

module posts() intersection() {
    both() for (p = [post_side, post_mid, post_rear])
        post(p[0], p[1], p[2], z_bottom, p == post_rear ? socket_z : 0);
    revolve(rear_out());
}

module rear_sockets_wall() both() difference() {
    post(post_rear[0], post_rear[1], post_rear[2], socket_z - e, 0);
    // gap in the socket wall, facing the middle
    translate([post_rear[0] - 10, post_rear[1] - 2.85, -2.75]) cube([8.29, 5.7, 10]);
}

module screw_holes() both() for (p = [post_side, post_mid, post_rear]) {
    rear = p == post_rear;
    roof = p[4];
    post(p[0], p[1], p[3] + hole_comp, z_bottom - 1, roof);
    translate([p[0], p[1], roof + bridge_skin])
        cylinder(h = 20, r = screw_r + hole_comp);
    if (rear) translate([p[0], p[1], socket_z])
        cylinder(h = 10, r1 = socket_r + hole_comp, r2 = socket_r + 10 * t1 + hole_comp);
    // countersunk lead-in where the recess meets the flat floor
    if (p == post_side) translate([p[0], p[1], z_bottom - e])
        cylinder(h = 0.9, r1 = p[3] + hole_comp + 1.4, r2 = p[3] + hole_comp + 0.5);
}

// ---- openings ----

module gap(a, b, sill) hull() {          // 1 degree wider per mm up, like the walls
    translate([a, 0, sill]) cube([b - a, 10, e]);
    translate([a + sill * t1, 0, 1]) cube([b - a - 2 * sill * t1, 10, e]);
}

module openings() {
    for (g = front_gaps) translate([0, -25, 0]) gap(g[0], g[1], g[2]);
    translate([96.5, 0, 0]) rotate([0, 0, 90]) mirror([0, 1, 0])
        gap(side_gap[0], side_gap[1], side_gap[2]);
}

// ---- floor fittings ----

module standoff(p) translate([p.x, p.y, 0]) difference() {
    union() {
        translate([0, 0, z_floor - e]) cylinder(h = standoff_top - z_floor + e, r1 = 3.12, r2 = 3.0);
        translate([0, 0, z_floor - e]) cylinder(h = 1, r1 = 4.1, r2 = 3.1);
    }
    translate([0, 0, z_floor]) cylinder(h = 20, r = pilot_d / 2);
}

module at_caster(profile) translate([caster_at.x, caster_at.y, 0])
    rotate_extrude($fn = 128) polygon(profile);

module caster_solid() at_caster([[0, z_bottom], [26.04, z_bottom], [25.75, -12.1],
    [7.61, -4.1], [6.14, -4.1], [5.88, 10.9], [0, 10.9]]);

// well for the wheel, then the hole for the caster's stem
module caster_hollow() at_caster([[0, z_bottom - 1], [23.5, z_bottom - 1], [23.25, -14.6],
    [5.11, -6.6], [3.44, -6.6], [3.25, 4.4], [3.37, 10.9], [3.37, 12], [0, 12]]);

// ---- long bin: on into the cleaning-head space ----

// The robot, read from the scan (tools/align_bay_scan.py; y and z good to 1 to 2 mm)
tabs   = [[-97, -82], [72, 90.2]];     // x of the two tabs low on the cavity's front wall
bay_fix = bay_gap - ridge_gap;         // the front wall and all on it are this much further forward than the scan says: 2.8
tab_y  = 27.65 + bay_fix;              // how far back they reach
tab_z  = [-22.9, -18.5];
wall_ribs = [-94.2, 88.2];             // two upright ribs beside them reach back to 29.4
wires  = [-86, -56];                   // what hangs from the roof here has the vacuum's wires on it

// Our picks
ext_w  = 101.2;                        // half width outside; the cavity narrows to 101.7 on the left
ext_t  = 2.5;                          // walls
rib_y  = [-23, -20.46];                // where iRobot's front wall was
wire_sill = -21.5;                     // the end wall is open above this, at the wires
hook_top  = -13;                       // the left pocket's top, under the wires
wire_x = [-78, -52];

module ext_outside() translate([0, 0, z_bottom]) {
    for (w = [[end_y, -z_bottom], [toe_y, toe_h]]) linear_extrude(w[1]) hull() both() {
        translate([ext_w - 4, w[0] - 4]) circle(4);
        translate([ext_w - 1, -27]) square(1);
    }
}
module ext_inside() difference() {
    translate([0, 0, z_floor]) linear_extrude(40) hull() both() {
        translate([ext_w - ext_t - 2, end_y - ext_t - 2]) circle(2);
        translate([ext_w - ext_t - 1, -26]) square(1);
    }
    // left standing: the rib, and the backs of the two pockets
    translate([-ext_w, rib_y[0], z_floor - 1]) cube([2 * ext_w, rib_y[1] - rib_y[0], rib_h + 1]);
    for (t = tabs) translate([t[0] - 3.5, tab_y - 3.2, z_floor - 1]) cube([t[1] - t[0] + 7, 10, hook_top - z_floor + 1]);
}
module tab_pockets() {
    z0 = tab_z[0] - tab_gap[1];
    z1 = tab_z[1] + tab_gap[0];
    for (t = tabs) hull() {
        translate([t[0] - 1.5, tab_y - 0.8, z0]) cube([t[1] - t[0] + 3, 10, z1 - z0]);
        translate([t[0] - 2, end_y - 0.6, z0 - 0.6]) cube([t[1] - t[0] + 4, 10, z1 - z0 + 1.2]);   // lead-in
    }
    for (x = wall_ribs) translate([x - 3.2, end_y - 1.1, tab_z[0]]) cube([6.4, 10, 40]);
}
module wire_opening() {
    translate([wire_x[0], end_y - 8, wire_sill]) cube([wire_x[1] - wire_x[0], 20, 40]);
    translate([wires[0] - 4, end_y - 8, hook_top]) cube([wire_x[1] - wires[0] + 4, 20, 40]);
}

module long_shell() { $long_wall = true; long_shell_(); }
module long_shell_() difference() {
    union() {
        difference() { union() { outside(); ext_outside(); } inside(); ext_inside(); }
        posts();
        rear_sockets_wall();
    }
    openings();
    screw_holes();
    tab_pockets();
    wire_opening();
}

// ---- add-on tray: the same space, for the bins already printed ----
// Two hooks drop into openings in the short bin's front wall and rest on their sills;
// the pockets hold the other end up on the robot's tabs. Print with supports (hooks only).

// [x from, x to, sill]: in front_gaps[1] and [2]; the rest is left open for cables
hooks = [[-87.0, -77.6, -19], [50.9, 70.9, -20.5]];
hook_gap = 0.25;                       // to the short bin's wall and sill
bolts = [-30, 35];                     // x of two M3 holes, also the guide to drill the bin's wall
bolt_z = -12;
back_t = 2.2;                          // back wall
function wall_out(z) = -20.46 - z * t1;     // the short bin's front wall, outside and inside
function wall_in(z)  = -22.29 + z * t1;

module yz(x0, x1, pts) translate([x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(x1 - x0) polygon(pts);

module addon() {
    g = hook_gap;
    back = [[wall_out(0) + g, 0], [wall_out(z_bottom) + g, z_bottom]];
    difference() {
        intersection() { ext_outside(); yz(-150, 150, [back[0], back[1], [60, z_bottom], [60, 0]]); }
        difference() {
            ext_inside();
            yz(-150, 150, [[-60, 1], [-60, z_bottom], back[1] + [back_t, 0], back[0] + [back_t, 0], back[0] + [back_t, 20], [-60, 20]]);
        }
        translate([0, -25, 0]) for (f = front_gaps) gap(f[0], f[1], f[2]);
        for (x = bolts) translate([x, -30, bolt_z]) rotate([-90, 0, 0]) cylinder(h = 20, d = 3.4);
        tab_pockets();
        wire_opening();
    }
    for (h = hooks) let (z = h[2] + g, y = wall_in(h[2]) - g) {
        // across the sills, then down behind the bin's wall
        yz(h[0], h[1], [[wall_out(0) + back_t, z], [wall_out(0) + back_t, z + 3.5], [y - 1, z + 3.5], [y - 2.2, z + 2.3],
                        [y - 2.2, -24], [y - 0.6, -24], [y, -23], [y, z]]);
        // closes the opening's lower edge in our own back wall, so the hook is rooted in it
        yz(h[0] - 2, h[1] + 2, [[wall_out(h[2]) + g, h[2] - 1], [wall_out(h[2]) + g, z + 3.5], [wall_out(0) + g + back_t + 1.5, z + 3.5], [wall_out(0) + g + back_t + 1.5, h[2] - 1]]);
    }
}

// ---- assembly ----

// The bin without its floor fittings
module shell() difference() {
    union() {
        difference() { outside(); inside(); }
        posts();
        rear_sockets_wall();
    }
    openings();
    screw_holes();
}

module bin() {
    difference() {
        union() { if (long) long_shell(); else shell(); if (caster) caster_solid(); }
        if (caster) caster_hollow();
    }
    for (p = standoffs) standoff(p);
    if (electronics == "lego") { if (long) long_rivet_posts(); else for (p = lego_holes) rivet_post(p); }
}

// Top 9 mm of the bin on a thin web: outline, rear curve, the six screws and
// the two sockets, for a fraction of the plastic. Prints without supports.
fit_z = -9.5;
module fit_test() {
    difference() {
        intersection() {
            union() {
                difference() { outside(); inside(); }
                posts();
                rear_sockets_wall();
            }
            translate([-150, -200, fit_z]) cube([300, 200, 20]);
        }
        openings();
        screw_holes();
    }
    difference() {
        intersection() {
            translate([0, 0, fit_z]) linear_extrude(1.2) difference() {
                translate([-101, -165]) square([202, 143]);
                for (x = [-76:38:76]) translate([x - 15, -88]) square([30, 54]);
                for (x = [-38:38:38]) translate([x - 15, -132]) square([30, 38]);
            }
            revolve(rear_out());
        }
        screw_holes();
    }
}

if (part == "fit_test") fit_test(); else if (part == "addon") addon(); else if (part == "bin") bin();   // "none": for include
