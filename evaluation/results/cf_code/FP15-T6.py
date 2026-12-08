import threading

def s1(robot_list):
    # robot_list = [robot1]
    # SubTask 1: Place Mug on CoffeeMachine - assigned to robot1
    GoToObject(robot_list[0], 'Mug')
    PickupObject(robot_list[0], 'Mug')
    GoToObject(robot_list[0], 'CoffeeMachine')
    PutObject(robot_list[0], 'Mug', 'CoffeeMachine')

def s2(robot_list):
    # robot_list = [robot3]
    # SubTask 2: Switch on CoffeeMachine - assigned to robot3
    GoToObject(robot_list[0], 'CoffeeMachine')
    SwitchOn(robot_list[0], 'CoffeeMachine')

# SubTasks are independent -> execute in parallel on robot1 and robot3
task1_thread = threading.Thread(target=s1, args=([robots[0]],))   # robot1
task2_thread = threading.Thread(target=s2, args=([robots[2]],))   # robot3
task1_thread.start()
task2_thread.start()
task1_thread.join()
task2_thread.join()