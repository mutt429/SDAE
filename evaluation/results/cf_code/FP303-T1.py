def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: s1
    # 1: Go to the Laptop using robot1.
    GoToObject(robot_list[0], 'Laptop')
    # 2: Switch on the Laptop using robot1.
    SwitchOn(robot_list[0], 'Laptop')

# Execute SubTask 1 using robot1
s1([robots[0]])