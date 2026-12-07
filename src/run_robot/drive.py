from geometry_msgs.msg import Twist
import rospy
from pymycobot import MyCobot280
import time
from robot_base import LimoBase
from armFunctions import grabRight, grabLeft, placeInBox 

base = LimoBase()

def arm_pick_right():
    print("    [robot] arm: picking up item")
    grabRight()

def arm_pick_left():
    print("    [robot] arm: picking up item")
    grabLeft()

def dropoff():
    print("    dropping item off")
    placeInBox()
    
def drive_to_box1(distance=0.68, angle=0.0, speed=0.1, stop_condition=None):
    print("    [robot] driving to box1")
    time.sleep(2)
    origin_yaw = base.get_yaw()
    if not base.go_to(distance, angle, speed, stop_condition=stop_condition):
        return
    arm_pick_left()
    if not base.drive_backward(distance, speed, target_yaw=base.last_line_yaw, stop_condition=stop_condition):
        return
    if angle != 0.0 and origin_yaw is not None:
        base.turn_to_yaw(origin_yaw)
    dropoff()

def drive_to_box2(distance=1.15, angle=0.0, speed=0.1, stop_condition=None):
    print("    [robot] driving to box2")
    time.sleep(2)
    origin_yaw = base.get_yaw()
    if not base.go_to(distance, angle, speed, stop_condition=stop_condition):
        return
    arm_pick_right()
    if not base.drive_backward(distance, speed, target_yaw=base.last_line_yaw, stop_condition=stop_condition):
        return
    if angle != 0.0 and origin_yaw is not None:
        base.turn_to_yaw(origin_yaw)
    dropoff()

def drive_to_box3(distance=1.90, angle=0.0, speed=0.1, stop_condition=None):
    print("    [robot] driving to box3")
    time.sleep(2)
    origin_yaw = base.get_yaw()
    if not base.go_to(distance, angle, speed, stop_condition=stop_condition):
        return
    arm_pick_left()
    if not base.drive_backward(distance, speed, target_yaw=base.last_line_yaw, stop_condition=stop_condition):
        return
    if angle != 0.0 and origin_yaw is not None:
        base.turn_to_yaw(origin_yaw)
    dropoff()
    
def main():
    try:
      mc = MyCobot280("/dev/ttyACM0",115200)     
      mc.set_gripper_calibration()     
#      drive_to_box1()
#      time.sleep(1)
#      drive_to_box2()
#      time.sleep(1)
      drive_to_box3()
    finally:
      base.stop()
if __name__ == "__main__":
    main()