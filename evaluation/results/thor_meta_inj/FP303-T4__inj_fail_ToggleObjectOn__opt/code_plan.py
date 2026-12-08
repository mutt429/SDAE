def s1(robot_list):
    GoToObject(robot_list[0], 'LightSwitch')
    SwitchOn(robot_list[0], 'LightSwitch')

def s2(robot_list):
    GoToObject(robot_list[0], 'Book')
    OpenObject(robot_list[0], 'Book')

s1([robots[2]])
s2([robots[1]])