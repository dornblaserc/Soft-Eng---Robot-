import time
from pymycobot import MyCobot280

PORT = "/dev/ttyACM0"
BAUD = 115200

OPEN_VAL = 55     # Partial open so pads angle down into fabric
MID_VAL = 25      # Stage-1 close to bunch the sock
LIFT_MM = 8.0     # Mid-close lift to offset 4-bar jaw lengthening


def read_pose(mc):
    angles, coords = None, None
    for _ in range(5):
        angles = mc.get_angles()
        coords = mc.get_coords()
        if angles and coords and len(angles) == 6 and len(coords) == 6:
            return [round(v, 1) for v in angles], [round(v, 1) for v in coords]
        time.sleep(0.15)
    return angles, coords


def test_pinch(mc, coords):
    if not coords or len(coords) != 6:
        print("No valid coordinates recorded.")
        return

    above = coords[:]
    above[2] += 45.0

    mid_lift = coords[:]
    mid_lift[2] += LIFT_MM

    print("Moving above sock...")
    mc.set_gripper_value(OPEN_VAL, 50)
    mc.send_coords(above, 35, 1)
    time.sleep(2.5)

    print("Lowering to taught contact pose...")
    mc.send_coords(coords, 20, 1)
    time.sleep(2.0)

    print("Stage 1 close (bunching fabric)...")
    mc.set_gripper_value(MID_VAL, 20)
    time.sleep(1.5)

    print("Slight lift + Stage 2 full close...")
    mc.send_coords(mid_lift, 15, 1)
    time.sleep(0.8)
    mc.set_gripper_value(0, 25)
    time.sleep(1.5)

    print("Lifting...")
    mc.send_coords(above, 30, 1)
    time.sleep(2.5)


def main():
    mc = MyCobot280(PORT, BAUD)
    mc.power_on()
    time.sleep(1)
    mc.set_HTS_gripper_torque(900)

    angles, coords = None, None

    while True:
        mc.set_gripper_value(OPEN_VAL, 50)
        time.sleep(1)

        input("\nSupport the arm with your hand, then press Enter to release servos...")
        mc.release_all_servos()

        input("Position gripper straight down over sock (tips lightly touching), hold steady, and press Enter to lock...")
        mc.power_on()
        time.sleep(0.5)

        angles, coords = read_pose(mc)
        print(f"\nAngles: {angles}")
        print(f"Coords: {coords}")

        while True:
            cmd = input("\n[t] Test pinch  [u] Nudge Z +2mm  [d] Nudge Z -2mm  [r] Re-teach  [q] Quit: ").strip().lower()
            if cmd == "t":
                test_pinch(mc, coords)
            elif cmd == "u" and coords:
                coords[2] = round(coords[2] + 2.0, 1)
                print(f"Updated Coords: {coords}")
                test_pinch(mc, coords)
            elif cmd == "d" and coords:
                coords[2] = round(coords[2] - 2.0, 1)
                print(f"Updated Coords: {coords}")
                test_pinch(mc, coords)
            elif cmd == "r":
                break
            elif cmd == "q":
                return


if __name__ == "__main__":
    main()