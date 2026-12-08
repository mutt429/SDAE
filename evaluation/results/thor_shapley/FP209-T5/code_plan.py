def s1(robot_list):
    GoToObject(robot_list[0], 'Vase')
    PickupObject(robot_list[0], 'Vase')
    GoToObject(robot_list[0], 'Sofa')
    PutObject(robot_list[0], 'Vase', 'Sofa')

s1([robots[0]])