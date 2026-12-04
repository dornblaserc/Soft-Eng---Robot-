import math
import time

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


def _clamp(val, limit):
    return max(-limit, min(limit, float(val)))


def _norm_angle(a):
    return math.atan2(math.sin(a), math.cos(a))


def _quat_to_yaw(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


class LimoBase:
    def __init__(
        self,
        cmd_topic="/cmd_vel",
        odom_topic="/odom",
        rate_hz=20,
        forward_angular_trim=0.0,
        backward_angular_trim=0.0,
        heading_kp=1.0,
        max_heading_corr=0.3,
        max_linear=0.5,
        max_angular=1.5,
    ):
        self.rate_hz = rate_hz
        self.forward_angular_trim = float(forward_angular_trim)
        self.backward_angular_trim = float(backward_angular_trim)
        self.heading_kp = float(heading_kp)
        self.max_heading_corr = abs(float(max_heading_corr))
        self.max_linear = abs(max_linear)
        self.max_angular = abs(max_angular)
        self._odom = None  # (x, y, yaw, timestamp)

        self.cmd_pub = rospy.Publisher(cmd_topic, Twist, queue_size=1)
        self.odom_sub = rospy.Subscriber(odom_topic, Odometry, self._odom_cb, queue_size=1)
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

    def _odom_cb(self, msg):
        p = msg.pose.pose.position
        yaw = _quat_to_yaw(msg.pose.pose.orientation)
        self._odom = (p.x, p.y, yaw, time.monotonic())

    def get_pose(self, max_age=1.0):
        odom = self._odom
        if odom is None or (time.monotonic() - odom[3]) > max_age:
            return None
        return odom[:3]

    def set_velocity(self, linear_x=0.0, angular_z=0.0):
        msg = Twist()
        msg.linear.x = _clamp(linear_x, self.max_linear)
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

    def drive(self, distance, speed=0.1, use_odom=True, stop_condition=None):
        if distance == 0 or speed <= 0:
            return False

        direction = 1.0 if distance > 0 else -1.0
        trim = self.forward_angular_trim if distance > 0 else self.backward_angular_trim
        target = abs(distance)
        speed = min(abs(speed), self.max_linear)

        start = self.get_pose() if use_odom else None
        est = target / speed
        timeout = (est * 1.5 + 0.5) if start else est

        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break

                elapsed = time.monotonic() - t0
                angular_z = trim

                if start:
                    curr = self.get_pose()
                    if curr:
                        dx = curr[0] - start[0]
                        dy = curr[1] - start[1]
                        proj = dx * math.cos(start[2]) + dy * math.sin(start[2])
                        if direction * proj >= target:
                            done = True
                            break
                        yaw_error = _norm_angle(curr[2] - start[2])
                        angular_z += _clamp(-self.heading_kp * yaw_error, self.max_heading_corr)
                    if elapsed >= timeout:
                        break
                elif elapsed >= timeout:
                    done = True
                    break

                self.set_velocity(direction * speed, angular_z)
                rate.sleep()
        finally:
            self.stop()

        return done

    def drive_forward(self, distance, speed=0.1, use_odom=True, stop_condition=None):
        if distance <= 0:
            return False
        return self.drive(abs(distance), speed, use_odom, stop_condition)

    def drive_backward(self, distance, speed=0.1, use_odom=True, stop_condition=None):
        if distance == 0:
            return False
        return self.drive(-abs(distance), speed, use_odom, stop_condition)

    def turn(self, angle_deg, speed=0.5, use_odom=True, stop_condition=None):
        if angle_deg == 0 or speed <= 0:
            return False

        direction = 1.0 if angle_deg > 0 else -1.0
        target = math.radians(abs(angle_deg))
        wz = min(abs(speed), self.max_angular)

        start = self.get_pose() if use_odom else None
        est = target / wz
        timeout = (est * 1.5 + 0.5) if start else est

        prev_yaw = start[2] if start else 0.0
        turned = 0.0
        t0 = time.monotonic()
        rate = rospy.Rate(self.rate_hz)
        done = False

        try:
            while not rospy.is_shutdown():
                if stop_condition and stop_condition():
                    break

                elapsed = time.monotonic() - t0
                if start:
                    curr = self.get_pose()
                    if curr:
                        turned += direction * _norm_angle(curr[2] - prev_yaw)
                        prev_yaw = curr[2]
                        if turned >= target:
                            done = True
                            break
                    if elapsed >= timeout:
                        break
                elif elapsed >= timeout:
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