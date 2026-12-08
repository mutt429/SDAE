def s1(robot_list):
    GoToObject(robot_list[0], 'Spatula')
    PickupObject(robot_list[0], 'Spatula')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Spatula', 'GarbageCan')

s1([robots[1]])