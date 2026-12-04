from pymycobot import MyCobot280
import time

def grabLeft():
        mc = MyCobot280("/dev/ttyACM0",115200)
        #^ sets arm to ms variable
        #dev/#### will have the # be different for each arm
        mc.power_on() #activates arm

        time.sleep(1)
#        mc.set_gripper_state(0, 50) #activates gripper
#        time.sleep(3)

        #Lines 15-18 reset the arm to a default position
        #mc.set_gripper_value(0, 50) #0 = full close, 2nd ## = speed
        #mc.send_angles([0,0,0,0,0,0,], 50) #return to start (for this file)
        #time.sleep(5)
        torque = mc.get_HTS_gripper_torque()
        print("Current gripper torque:", torque)
        mc.set_HTS_gripper_torque(900)
        print("Current gripper torque:", torque)
        mc.set_gripper_value(100, 50) #100 = full open, 2nd ## = speed
        time.sleep(1)

        mc.send_angles([14,0,0,0,-40,0], 50) #servo 1 and 5
        time.sleep(3)

        mc.send_angles([14,-140,35,15,-40,0], 50) #servo 2,3,4
        time.sleep(3)

        mc.set_gripper_value(0, 50) #100 = full open, 2nd ## = speed
        time.sleep(3)

        mc.send_angles([0,0,0,0,0,0,], 50) #return to start (for this file)
        time.sleep(5)



def grabRight():
    mc = MyCobot280("/dev/ttyACM0",115200)
    #^ sets arm to ms variable
    #dev/#### will have the # be different for each arm
    mc.power_on() #activates arm
    time.sleep(1)
#    mc.set_gripper_state(0, 50) #activates gripper
#    time.sleep(3)

    #Lines 15-18 reset the arm to a default position
    #mc.set_gripper_value(0, 50) #0 = full close, 2nd ## = speed
    #mc.send_angles([0,0,0,0,0,0,], 50) #return to start (for this file)
    #time.sleep(5)

    mc.set_gripper_value(100, 50) #100 = full open, 2nd ## = speed
    time.sleep(1)

    mc.send_angles([14,0,0,0,135,0], 50) #servo 1 and 5
    time.sleep(3)

    mc.send_angles([14,140,-25,-15,135,0], 50) #servo 2,3,4
    time.sleep(3)

    mc.set_gripper_value(15, 50) #100 = full open, 2nd ## = speed
    time.sleep(3)

    mc.send_angles([0,0,0,0,0,0,], 50) #return to start (for this file)
    time.sleep(5)

def placeInBox():
        mc = MyCobot280("/dev/ttyACM0",115200)

        mc.send_angles([16,110,-25,0,135,0,], 50) #place in box
        time.sleep(6)

        mc.set_gripper_value(100, 50) #100 = full open, 2nd ## = speed
        time.sleep(3)

if __name__ == "__main__":
  start_grab()