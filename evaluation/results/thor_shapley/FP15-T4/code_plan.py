def s1(robot_list):
    GoToObject(robot_list[0], 'Microwave')
    OpenObject(robot_list[0], 'Microwave')
    GoToObject(robot_list[0], 'Potato')
    PickupObject(robot_list[0], 'Potato')
    GoToObject(robot_list[0], 'Microwave')
    PutObject(robot_list[0], 'Potato', 'Microwave')
    CloseObject(robot_list[0], 'Microwave')
    SwitchOn(robot_list[0], 'Microwave')
    SwitchOff(robot_list[0], 'Microwave')
    OpenObject(robot_list[0], 'Microwave')
    PickupObject(robot_list[0], 'Potato')

def s2(robot_list):
    GoToObject(robot_list[0], 'Fridge')
    OpenObject(robot_list[0], 'Fridge')
    PutObject(robot_list[0], 'Potato', 'Fridge')
    CloseObject(robot_list[0], 'Fridge')

s1([robots[0]])
s2([robots[1]])