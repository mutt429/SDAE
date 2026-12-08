def s1(robot_list):
    GoToObject(robot_list[0], 'Watch')
    PickupObject(robot_list[0], 'Watch')
    GoToObject(robot_list[0], 'Box')
    PutObject(robot_list[0], 'Watch', 'Box')

def s2(robot_list):
    GoToObject(robot_list[0], 'WateringCan')
    PickupObject(robot_list[0], 'WateringCan')
    GoToObject(robot_list[0], 'CoffeeTable')
    PutObject(robot_list[0], 'WateringCan', 'CoffeeTable')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()