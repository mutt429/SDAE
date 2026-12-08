def s1(robot_list):
    GoToObject(robot_list[0], 'Egg')
    PickupObject(robot_list[0], 'Egg')
    GoToObject(robot_list[0], 'Plate')
    PutObject(robot_list[0], 'Egg', 'Plate')

def s2(robot_list):
    GoToObject(robot_list[0], 'Tomato')
    PickupObject(robot_list[0], 'Tomato')
    GoToObject(robot_list[0], 'Plate')
    PutObject(robot_list[0], 'Tomato', 'Plate')

def s3(robot_list):
    GoToObject(robot_list[0], 'Plate')
    PickupObject(robot_list[0], 'Plate')
    GoToObject(robot_list[0], 'Microwave')
    OpenObject(robot_list[0], 'Microwave')
    PutObject(robot_list[0], 'Plate', 'Microwave')
    CloseObject(robot_list[0], 'Microwave')

t0_0 = threading.Thread(target=s1, args=([robots[2]],))
t0_1 = threading.Thread(target=s2, args=([robots[0], robots[1], robots[2]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()
s3([robots[0], robots[1], robots[2]])