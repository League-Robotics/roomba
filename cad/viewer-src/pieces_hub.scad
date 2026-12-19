// One named piece of the hub frame assembly, in place, for the 3D viewer (see build.sh).
include <../scad/hub_frame.scad>
piece = "hub_frame";

if      (piece == "hub_frame") frame();
else if (piece == "hub_sheet") hub_sheet();
else if (piece == "hub_body")  hub_body();
else if (piece == "hub_pins")  pins();
