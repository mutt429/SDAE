import threading

def s1(robot_list):
    # robot_list = [robot2]
    # SubTask 1: Book -> GarbageCan (assigned to robot2, mass 5.0 >= 0.5)
    GoToObject(robot_list[0], 'Book')
    PickupObject(robot_list[0], 'Book')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Book', 'GarbageCan')

def s2(robot_list):
    # robot_list = [robot1]
    # SubTask 2: Newspaper -> GarbageCan (assigned to robot1, mass 0.4 >= 0.2)
    GoToObject(robot_list[0], 'Newspaper')
    PickupObject(robot_list[0], 'Newspaper')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'Newspaper', 'GarbageCan')

# Subtasks are independent -> execute in parallel
t1 = threading.Thread(target=s1, args=([robots[1]],))   # robot2
t2 = threading.Thread(target=s2, args=([robots[0]],))   # robot1
t1.start()
t2.start()
t1.join()
t2.join()