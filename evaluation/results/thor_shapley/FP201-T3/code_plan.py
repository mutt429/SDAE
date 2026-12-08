def s1(robot_list):
    GoToObject(robot_list[0], 'Box')
    PickupObject(robot_list[0], 'Box')
    GoToObject(robot_list[0], 'Sofa')
    PutObject(robot_list[0], 'Box', 'Sofa')

def s2(robot_list):
    GoToObject(robot_list[0], 'Bowl')
    PickupObject(robot_list[0], 'Bowl')
    GoToObject(robot_list[0], 'Box')
    PutObject(robot_list[0], 'Bowl', 'Box')

s1([robots[0]])
s2([robots[1]])