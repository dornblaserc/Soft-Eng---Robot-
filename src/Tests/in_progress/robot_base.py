import math
import time

import rospy
from geometry_msgs.msg import Twist


def _clamp(val, limit):
    return max(-limit, min(limit, float(val)))


class LimoBase:
    def __init__(
        self,
        cmd_topic="/cmd_vel",
        rate_hz=20,
        angular_trim=-0.01,
        max_linear=0.5,
        max_angular=1.5,
    ):
        self.rate_hz = rate_hz
        self.angular_trim = angular_trim
        self.max_linear = abs(max_linear)
        self.max_angular = abs(max_angular)

        self.cmd_pub = rospy.Publisher(cmd_topic, Twist, queue_size=1)
        rospy.on_shutdown(self.stop)

        deadline = time.monotonic() + 2.0
        while not rospy.is_shutdown() and self.cmd_pub.get_num_connections() == 0:
            if time.monotonic() >= deadline:
                break
            rospy.sleep(0.05)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False

    def set_velocity(self, linear_x=0.0, angular_z=0.0, linear_y=0.0):
        msg = Twist()
        msg.linear.x = _clamp(linear_x, self.max_linear)
        msg.linear.y = _clamp(linear_y, self.max_linear)
        msg.angular.z = _clamp(angular_z, self.max_angular)
        try:
            self.cmd_pub.publish(msg)
        except rospy.ROSException:
            pass

    def stop(self):
        zero = Twist()
        for i in range(4):
            try:
                self.cmd_pub.publish(zero)
            except rospy.ROSException:
                break
            if i < 3:
                time.sleep(0.05)

    def drive(self, distance, speed=0.1, stop_condition=None):
        if distance == 0 or speed <= 0:
            return False

        direction = 1.0 if distance > 0 else -1.0
        speed = min(abs(speed), self.max_linear)
        duration = abs(distance) / speed

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break
                if (time.monotonic() - t0) >= duration:
                    done = True
                    break
                self.set_velocity(direction * speed, direction * self.angular_trim)
                rate.sleep()
        finally:
            self.stop()

        return done

    def drive_forward(self, distance, speed=0.1, stop_condition=None):
        if distance <= 0:
            return False
        return self.drive(abs(distance), speed, stop_condition)

    def drive_backward(self, distance, speed=0.1, stop_condition=None):
        if distance == 0:
            return False
        return self.drive(-abs(distance), speed, stop_condition)

    def strafe(self, distance, speed=0.1, stop_condition=None):
        if distance == 0 or speed <= 0:
            return False

        direction = 1.0 if distance > 0 else -1.0
        speed = min(abs(speed), self.max_linear)
        duration = abs(distance) / speed

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break
                if (time.monotonic() - t0) >= duration:
                    done = True
                    break
                self.set_velocity(linear_y=direction * speed)
                rate.sleep()
        finally:
            self.stop()

        return done

    def turn(self, angle_deg, speed=0.5, stop_condition=None):
        if angle_deg == 0 or speed <= 0:
            return False

        direction = 1.0 if angle_deg > 0 else -1.0
        wz = min(abs(speed), self.max_angular)
        duration = math.radians(abs(angle_deg)) / wz

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break
                if (time.monotonic() - t0) >= duration:
                    done = True
                    break
                self.set_velocity(angular_z=direction * wz)
                rate.sleep()
        finally:
            self.stop()

        return done

    def drive_arc(self, linear_x, angular_z, duration, stop_condition=None):
        if duration <= 0:
            return False

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break
                if (time.monotonic() - t0) >= duration:
                    done = True
                    break
                self.set_velocity(linear_x=linear_x, angular_z=angular_z)
                rate.sleep()
        finally:
            self.stop()

        return done