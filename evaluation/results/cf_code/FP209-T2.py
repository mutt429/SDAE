import threading

def s1(robot_list):
    # robot_list = [robot1]
    # SubTask 1: Break the Vase (assigned to robot1)
    GoToObject(robot_list[0], 'Vase')
    BreakObject(robot_list[0], 'Vase')

def s2(robot_list):
    # robot_list = [robot2]
    # SubTask 2: Switch on the Television (assigned to robot2)
    GoToObject(robot_list[0], 'Television')
    SwitchOn(robot_list[0], 'Television')

# Perform SubTask 1 and SubTask 2 in parallel
task1_thread = threading.Thread(target=s1, args=([robots[0]],))
task2_thread = threading.Thread(target=s2, args=([robots[1]],))

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()