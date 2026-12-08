def s1(robot_list):
    GoToObject(robot_list[0], 'Laptop')
    OpenObject(robot_list[0], 'Laptop')

def s2(robot_list):
    GoToObject(robot_list[0], 'Laptop')
    SwitchOn(robot_list[0], 'Laptop')

s1([robots[2]])
s2([robots[0]])