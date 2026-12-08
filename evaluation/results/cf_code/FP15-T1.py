# TASK ALLOCATION
# Only 1 robot available (robot1). Robot1 has all required skills 
# (GoToObject, SwitchOff) and sufficient mass capacity (100 >= 0.0).
# No team required. Single subtask → executed directly, no parallelism.

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Turn off the light
    # 1: Go to the LightSwitch using robot1.
    GoToObject(robot_list[0], 'LightSwitch')
    # 2: Switch off the LightSwitch using robot1.
    SwitchOff(robot_list[0], 'LightSwitch')

# Execute SubTask 1 using robot1
s1([robots[0]])
# Task turn off the light is done