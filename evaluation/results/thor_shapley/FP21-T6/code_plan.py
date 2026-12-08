def s1(robot_list):
    GoToObject(robot_list[0], 'Knife')
    PickupObject(robot_list[0], 'Knife')
    GoToObject(robot_list[0], 'Apple')
    SliceObject(robot_list[0], 'Apple')

def s2(robot_list):
    GoToObject(robot_list[0], 'Apple')
    PickupObject(robot_list[0], 'Apple')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Apple', 'GarbageCan')

s1([robots[0]])
s2([robots[1]])