# TASK ALLOCATION
# Both robots share identical skills (13 each) and identical mass capacity (100).
# Focus: Task Allocation based on Mass alone.
# SubTask 1 (s1): GoToObject + SwitchOff on FloorLamp (mass 3.93).
#   - Skills: both robots have GoToObject and SwitchOff. ✓
#   - Mass: robot1 mass 100 >= 3.93. ✓ (no team needed)
# Only one subtask exists -> no parallel/serial decision needed.
# Minimum robots: assign to a single robot. Choose robot1.

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Turn off the FloorLamp
    # 1: Go to the FloorLamp using robot1.
    GoToObject(robot_list[0], 'FloorLamp')
    # 2: Switch off the FloorLamp using robot1.
    SwitchOff(robot_list[0], 'FloorLamp')

# Execute SubTask 1 using robot1
s1([robots[0]])
# Task turn off the FloorLamp is done