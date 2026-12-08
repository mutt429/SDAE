def s1(robot_list):
    GoToObject(robot_list[0], 'Plunger')
    PickupObject(robot_list[0], 'Plunger')
    GoToObject(robot_list[0], 'Cabinet')
    PutObject(robot_list[0], 'Plunger', 'Cabinet')

def s2(robot_list):
    GoToObject(robot_list[0], 'LightSwitch')
    SwitchOff(robot_list[0], 'LightSwitch')

t0_0 = threading.Thread(target=s1, args=([robots[1]],))
t0_1 = threading.Thread(target=s2, args=([robots[0]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()