import threading

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Move Box to Sofa
    # 1: Go to the Box using robot1.
    GoToObject(robot_list[0], 'Box')
    # 2: Pick up the Box using robot1.
    PickupObject(robot_list[0], 'Box')
    # 3: Go to the Sofa using robot1.
    GoToObject(robot_list[0], 'Sofa')
    # 4: Put the Box on the Sofa using robot1.
    PutObject(robot_list[0], 'Box', 'Sofa')

def s2(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 2: Put Bowl in Box
    # 1: Go to the Bowl using robot2.
    GoToObject(robot_list[0], 'Bowl')
    # 2: Pick up the Bowl using robot2.
    PickupObject(robot_list[0], 'Bowl')
    # 3: Go to the Box using robot2.
    GoToObject(robot_list[0], 'Box')
    # 4: Put the Bowl in the Box using robot2.
    PutObject(robot_list[0], 'Bowl', 'Box')

# Execute SubTask 1 with robot1 (mass 0.30 <= 0.4)
# Execute SubTask 2 with robot2 (mass 0.47 <= 1.0)
t1 = threading.Thread(target=s1, args=([robots[0]],))
t2 = threading.Thread(target=s2, args=([robots[1]],))
t1.start()
t2.start()
t1.join()
t2.join()