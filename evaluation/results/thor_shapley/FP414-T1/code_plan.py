def s1(robot_list):
    GoToObject(robot_list[0], 'Faucet')
    SwitchOn(robot_list[0], 'Faucet')

s1([robots[0]])