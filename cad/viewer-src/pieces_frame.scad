// One named piece of the plate frame assembly, in place, for the 3D viewer (see build.sh).
include <../scad/plate_frame.scad>
piece = "frame_middle";

if      (piece == "frame_left")     frame_part("left");
else if (piece == "frame_middle")   frame_part("middle");
else if (piece == "frame_right")    frame_part("right");
else if (piece == "link_pins")      link_pins();
else if (piece == "faceplate")      faceplate();
else if (piece == "button_panel")   button_panel();
else if (piece == "buttons")        buttons();
else if (piece == "grommet")        grommet();
else if (piece == "screws")         screws();
else if (piece == "channel")        channel_floor();
else if (piece == "serial_plug")    serial_plug();
else if (piece == "cable")          cable();
// the panels are only for looking at: coarse holes keep the page small
else if (piece == "panels_three")   panels_three($fn = 12);
else if (piece == "panel_middle")   panel_middle($fn = 12);
else if (piece == "panel_side_front") panel_sideways_front($fn = 12);
else if (piece == "panel_side_rear")  panel_sideways_rear($fn = 12);
