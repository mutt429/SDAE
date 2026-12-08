import threading

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Move the Vase to the DiningTable
    # 1: Go to the Vase using robot1.
    GoToObject(robot_list[0], 'Vase')
    # 2: Pick up the Vase using robot1.
    PickupObject(robot_list[0], 'Vase')
    # 3: Go to the DiningTable using robot1.
    GoToObject(robot_list[0], 'DiningTable')
    # 4: Put the Vase on the DiningTable using robot1.
    PutObject(robot_list[0], 'Vase', 'DiningTable')

def s2(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 2: Open the Book
    # 1: Go to the Book using robot2.
    GoToObject(robot_list[0], 'Book')
    # 2: Open the Book using robot2.
    OpenObject(robot_list[0], 'Book')

# SubTask 1 assigned to robot1 (skills: GoToObject, PickupObject, PutObject)
# SubTask 2 assigned to robot2 (skills: GoToObject, OpenObject)
# Subtasks are independent -> execute in parallel

t1 = threading.Thread(target=s1, args=([robots[0]],))   # robot1
t2 = threading.Thread(target=s2, args=([robots[1]],))   # robot2
t1.start()
t2.start()
t1.join()
t2.join()