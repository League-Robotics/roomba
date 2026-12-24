"""Where two things are that this repository takes from the ones beside it: how the shop's cameras are read (table.py, paint.py: League-Robotics/busbot-core,
hub/tools), and how they were measured (welding_table.json: busboom-home-network). Both were in busboom-home-network's services/robot-hub before December 2026.
BUSBOT_CORE and HOME_NETWORK_REPO say where the two checkouts are, if not in the usual place beside robot-projects.
    neighbours.py table.py          where that file is, for playbooks"""
import os, sys

UP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../..")
NET = os.environ.get("HOME_NETWORK_REPO") or os.path.join(UP, "home-projects/busboom-home-network"); OLD = os.path.join(NET, "services/robot-hub")
CORE = os.environ.get("BUSBOT_CORE") or os.path.join(UP, "busbot-core")


def first(*paths): return next((os.path.normpath(p) for p in paths if os.path.exists(p)), os.path.normpath(paths[0]))


TOOLS = os.path.dirname(first(os.path.join(CORE, "hub/tools/table.py"), os.path.join(OLD, "tools/table.py")))
WELDING_TABLE = first(os.path.join(NET, "subnets/robot-garage/site/welding_table.json"), os.path.join(OLD, "map/welding_table.json"))


if __name__ == "__main__": print({"table.py": os.path.join(TOOLS, "table.py"), "welding_table.json": WELDING_TABLE}[sys.argv[1]])
