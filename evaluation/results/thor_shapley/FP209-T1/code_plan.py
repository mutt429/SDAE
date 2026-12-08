def s1(robot_list):
    GoToObject(robot_list[0], 'FloorLamp')
    SwitchOff(robot_list[0], 'FloorLamp')

s1([robots[0]])