def s1(robot_list):
    GoToObject(robot_list[0], 'Faucet')
    SwitchOn(robot_list[0], 'Faucet')

def s2(robot_list):
    GoToObject(robot_list[0], 'ToiletPaper')
    PickupObject(robot_list[0], 'ToiletPaper')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'ToiletPaper', 'GarbageCan')

t0_0 = threading.Thread(target=s1, args=([robots[1]],))
t0_1 = threading.Thread(target=s2, args=([robots[2]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()