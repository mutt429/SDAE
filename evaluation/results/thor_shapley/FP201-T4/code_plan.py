def s1(robot_list):
    GoToObject(robot_list[0], 'Vase')
    PickupObject(robot_list[0], 'Vase')
    GoToObject(robot_list[0], 'DiningTable')
    PutObject(robot_list[0], 'Vase', 'DiningTable')

def s2(robot_list):
    GoToObject(robot_list[0], 'Book')
    OpenObject(robot_list[0], 'Book')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()