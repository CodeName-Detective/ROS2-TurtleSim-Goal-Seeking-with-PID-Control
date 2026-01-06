import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
import math
import tf_transformations
from ament_index_python.packages import get_package_share_directory
import os
import time


class TurtleWaypointController(Node):
    def __init__(self):
        super().__init__('turtle_controller')

        self.waypoints = []
        self.read_waypoints('goals.txt')

        ###############################

        self.waypoint_idx = 0
        self.theta_threshold_radians = 0.5
        self.distance_threshold = 0.1
        
        self.max_linear_velocity = 0.5 #meter/sec
        self.max_angular_velocity = 0.1 #rad/sec
        
        self.twist_msg = Twist()
        
        self._prev_error = {
            'linear_velocity': 0,
            'angular_velocity': 0
        }
        
        self._accumulated_error = {
            'linear_velocity': 0,
            'angular_velocity': 0
        }
        
        self.time_period = 1
        
        self.get_logger().info(f'*********Next Goal point: {self.waypoints[self.waypoint_idx][0]}, {self.waypoints[self.waypoint_idx][1]}********')
        self.publisher_ = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        
        self.subscription = self.create_subscription(
            Odometry,
            '/turtle1/odom',
            self.listener_callback,
            10)

        ###############################

    def read_waypoints(self, filename):
        goals_filepath = os.path.join(get_package_share_directory('goal_seek'),"config", filename)
        ###############################
        with open(goals_filepath, "r") as file:
            lines = file.readlines()
            for line in lines:
                coordinates = line.replace("\n", "").split(' ')
                self.waypoints.append([float(coordinates[0]), float(coordinates[1])])

        ###############################

    ###############################
    def wrap_angle(self, angle):
        shift_by_pi = angle + math.pi
        wrap_0_to_2pi = shift_by_pi % (2*math.pi)
        wrap_minus_pi_to_pi = wrap_0_to_2pi - math.pi
        return wrap_minus_pi_to_pi
    
    def angular_velocity_PID_controller(self, delta_yaw, K_p=1.0, K_d=1.0, K_i=1.0):
        
        angular_velocity = K_p * delta_yaw + K_d * (self._prev_error['angular_velocity']/self.time_period) + K_i * self._accumulated_error['angular_velocity']
        
        # Clipping angular Velocity
        if angular_velocity > self.max_angular_velocity:
            return self.max_angular_velocity
        elif angular_velocity < -self.max_angular_velocity:
            return -self.max_angular_velocity
        else:
            return angular_velocity
    
    def linear_velocity_PID_controller(self, delta_distance, K_p=1.0, K_d=1.0, K_i=1.0):
        linear_velocity = K_p * delta_distance + K_d * (self._prev_error['linear_velocity']/self.time_period) + K_i * self._accumulated_error['linear_velocity']
        
        # Clipping Linear Velocity
        if linear_velocity > self.max_linear_velocity:
            return self.max_linear_velocity
        elif linear_velocity < -self.max_linear_velocity:
            return -self.max_linear_velocity
        else:
            return linear_velocity
    ###############################

    def listener_callback(self, odom: Odometry):
        x = odom.pose.pose.position.x
        y = odom.pose.pose.position.y
        
        theta_quaternion = odom.pose.pose.orientation
        _ , _, current_yaw = tf_transformations.euler_from_quaternion([theta_quaternion.x, theta_quaternion.y, theta_quaternion.z, theta_quaternion.w])
        
        linear_velocity = odom.twist.twist.linear.x
        angular_velocity = odom.twist.twist.angular.z
        
        delta_x = self.waypoints[self.waypoint_idx][0] - x
        delta_y = self.waypoints[self.waypoint_idx][1] - y
        delta_theta_radians = self.wrap_angle(math.atan2(delta_y,delta_x)-current_yaw)
        distance = math.sqrt(delta_x**2 + delta_y**2)
        
        if abs(delta_theta_radians) > self.theta_threshold_radians:
            linear_velocity = 0
            # Proportional Controller
            angular_velocity = self.angular_velocity_PID_controller(delta_theta_radians, K_p=0.5, K_d=0.2, K_i=0.2)

        else:
            if distance > self.distance_threshold:
                #linear_velocity = self.max_linear_velocity
                linear_velocity = self.linear_velocity_PID_controller(distance, K_p=0.5, K_d=0.5, K_i=0.2)
                
            else:
                self.get_logger().info(f'*********Reached Goal point: {x}, {y}********')
                time.sleep(5)
                self.waypoint_idx += 1
                
                self._prev_error = {
                    'linear_velocity': 0,
                    'angular_velocity': 0
                }
                
                self._accumulated_error = {
                    'linear_velocity': 0,
                    'angular_velocity': 0
                }
                
                
                linear_velocity = 0
                if self.waypoint_idx >= len(self.waypoints):
                    self.get_logger().info('********Reached End Goal********')
                    time.sleep(5)
                    self.waypoint_idx = 0
                    self.get_logger().info(f'*********Next Goal point: {self.waypoints[self.waypoint_idx][0]}, {self.waypoints[self.waypoint_idx][1]}********')
                else:
                    self.get_logger().info(f'*********Next Goal point: {self.waypoints[self.waypoint_idx][0]}, {self.waypoints[self.waypoint_idx][1]}********')
        
        self.twist_msg.linear.x = float(linear_velocity)
        self.twist_msg.angular.z = float(angular_velocity)
        self.publisher_.publish(self.twist_msg)
        
        self._prev_error['linear_velocity'] = distance
        self._prev_error['angular_velocity'] = delta_theta_radians
        
        self._accumulated_error['linear_velocity'] += distance
        self._accumulated_error['angular_velocity'] += delta_theta_radians

def main(args=None):
    ###############################

    rclpy.init(args=args)
    turtle_controller_node = TurtleWaypointController()
    rclpy.spin(turtle_controller_node)
    turtle_controller_node.destroy_node()
    rclpy.shutdown()

    ###############################


if __name__ == '__main__':
    main()
