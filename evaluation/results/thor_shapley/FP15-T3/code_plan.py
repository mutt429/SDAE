def s1(robot_list):
    GoToObject(robot_list[0], 'Knife')
    PickupObject(robot_list[0], 'Knife')
    GoToObject(robot_list[0], 'Lettuce')
    SliceObject(robot_list[0], 'Lettuce')
    GoToObject(robot_list[0], 'CounterTop')
    PutObject(robot_list[0], 'Knife', 'CounterTop')

def s2(robot_list):
    GoToObject(robot_list[0], 'Mug')
    PickupObject(robot_list[0], 'Mug')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Mug', 'GarbageCan')

def s3(robot_list):
    GoToObject(robot_list[0], 'LightSwitch')
    SwitchOff(robot_list[0], 'LightSwitch')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_2 = threading.Thread(target=s3, args=([robots[2]],))
t0_0.start()
t0_1.start()
t0_2.start()
t0_0.join()
t0_1.join()
t0_2.join()