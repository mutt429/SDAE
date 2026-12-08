import threading

def s1(robot_list):
    # robot_list = [robot2]
    # SubTask 1: Move Watch to Box — assigned to robot2
    GoToObject(robot_list[0], 'Watch')
    PickupObject(robot_list[0], 'Watch')
    GoToObject(robot_list[0], 'Box')
    PutObject(robot_list[0], 'Watch', 'Box')

def s2(robot_list):
    # robot_list = [robot1]
    # SubTask 2: Move WateringCan to CoffeeTable — assigned to robot1
    GoToObject(robot_list[0], 'WateringCan')
    PickupObject(robot_list[0], 'WateringCan')
    GoToObject(robot_list[0], 'CoffeeTable')
    PutObject(robot_list[0], 'WateringCan', 'CoffeeTable')

# Perform SubTask 1 (robot2) and SubTask 2 (robot1) in parallel
task1_thread = threading.Thread(target=s1, args=([robots[1]],))   # robot2
task2_thread = threading.Thread(target=s2, args=([robots[0]],))   # robot1
task1_thread.start()
task2_thread.start()
task1_thread.join()
task2_thread.join()