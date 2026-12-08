def s1(robot_list):
    GoToObject(robot_list[0], 'Knife')
    PickupObject(robot_list[0], 'Knife')
    GoToObject(robot_list[0], 'Tomato')
    SliceObject(robot_list[0], 'Tomato')
    GoToObject(robot_list[0], 'CounterTop')
    PutObject(robot_list[0], 'Knife', 'CounterTop')

s1([robots[0]])