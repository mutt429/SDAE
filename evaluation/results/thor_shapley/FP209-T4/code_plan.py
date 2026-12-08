def s1(robot_list):
    GoToObject(robot_list[0], 'Book')
    PickupObject(robot_list[0], 'Book')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Book', 'GarbageCan')

def s2(robot_list):
    GoToObject(robot_list[0], 'Newspaper')
    PickupObject(robot_list[0], 'Newspaper')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Newspaper', 'GarbageCan')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()