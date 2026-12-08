def s1(robot_list):
    GoToObject(robot_list[0], 'Book')
    PickupObject(robot_list[0], 'Book')
    GoToObject(robot_list[0], 'Box')
    PutObject(robot_list[0], 'Book', 'Box')

def s2(robot_list):
    GoToObject(robot_list[0], 'CellPhone')
    SwitchOn(robot_list[0], 'CellPhone')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()