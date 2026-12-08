def s1(robot_list):
    GoToObject(robot_list[0], 'Watch')
    PickupObject(robot_list[0], 'Watch')
    GoToObject(robot_list[0], 'Drawer')
    OpenObject(robot_list[0], 'Drawer')
    PutObject(robot_list[0], 'Watch', 'Drawer')

def s2(robot_list):
    GoToObject(robot_list[0], 'KeyChain')
    PickupObject(robot_list[0], 'KeyChain')
    GoToObject(robot_list[0], 'Drawer')
    OpenObject(robot_list[0], 'Drawer')
    PutObject(robot_list[0], 'KeyChain', 'Drawer')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()