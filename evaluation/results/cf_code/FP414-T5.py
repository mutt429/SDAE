import threading

def s1(robot_list):
    # robot_list = [robot2]
    # SubTask 1: Turn on the faucet - assigned to robot2
    GoToObject(robot_list[0], 'Faucet')
    SwitchOn(robot_list[0], 'Faucet')

def s2(robot_list):
    # robot_list = [robot3]
    # SubTask 2: Throw toilet paper in trash - assigned to robot3
    GoToObject(robot_list[0], 'ToiletPaper')
    PickupObject(robot_list[0], 'ToiletPaper')
    GoToObject(robot_list[0], 'GarbageCan')
    PutObject(robot_list[0], 'ToiletPaper', 'GarbageCan')

# Perform SubTask 1 and SubTask 2 in parallel
task1_thread = threading.Thread(target=s1, args=([robots[1]],))   # robot2
task2_thread = threading.Thread(target=s2, args=([robots[2]],))   # robot3

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()