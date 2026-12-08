def s1(robot_list):
    GoToObject(robot_list[0], 'Cloth')
    PickupObject(robot_list[0], 'Cloth')
    GoToObject(robot_list[0], 'GarbageCan')
    ThrowObject(robot_list[0], 'Cloth')

def s2(robot_list):
    GoToObject(robot_list[0], 'Faucet')
    SwitchOn(robot_list[0], 'Faucet')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[0]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()