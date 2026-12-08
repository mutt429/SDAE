import threading

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Move Book to Box
    # 1: Go to the Book using robot1.
    GoToObject(robot_list[0], 'Book')
    # 2: Pick up the Book using robot1.
    PickupObject(robot_list[0], 'Book')
    # 3: Go to the Box using robot1.
    GoToObject(robot_list[0], 'Box')
    # 4: Put the Book in the Box using robot1.
    PutObject(robot_list[0], 'Book', 'Box')

def s2(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 2: Switch on CellPhone
    # 1: Go to the CellPhone using robot2.
    GoToObject(robot_list[0], 'CellPhone')
    # 2: Switch on the CellPhone using robot2.
    SwitchOn(robot_list[0], 'CellPhone')

# SubTask 1 assigned to Robot 1
# SubTask 2 assigned to Robot 2
# Both subtasks are independent -> execute in parallel
task1_thread = threading.Thread(target=s1, args=([robots[0]],))
task2_thread = threading.Thread(target=s2, args=([robots[1]],))

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()