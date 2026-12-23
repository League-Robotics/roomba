// One named piece of the hub side frame assembly, in place, for the 3D viewer (see build.sh).
include <../scad/hub_side_frame.scad>
piece = "hub_side_frame";

if      (piece == "hub_side_frame") frame();
else if (piece == "hub_sheet")  hub_sheet();
else if (piece == "hub_body")   hub_body();
else if (piece == "hub_pins")   pins();
