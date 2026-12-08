import threading

def s1(robot):
    GoToObject(robot, 'Knife')
    PickupObject(robot, 'Knife')
    GoToObject(robot, 'Lettuce')
    SliceObject(robot, 'Lettuce')
    GoToObject(robot, 'CounterTop')
    PutObject(robot, 'Knife', 'CounterTop')

def s2(robot):
    GoToObject(robot, 'Mug')
    PickupObject(robot, 'Mug')
    GoToObject(robot, 'GarbageCan')
    PutObject(robot, 'Mug', 'GarbageCan')

def s3(robot):
    GoToObject(robot, 'LightSwitch')
    SwitchOff(robot, 'LightSwitch')

# robot2 -> s1, robot3 -> s2, robot1 -> s3 (all in parallel)
t1 = threading.Thread(target=s1, args=(robots[1],))  # robot2
t2 = threading.Thread(target=s2, args=(robots[2],))  # robot3
t3 = threading.Thread(target=s3, args=(robots[0],))  # robot1
t1.start(); t2.start(); t3.start()
t1.join(); t2.join(); t3.join()