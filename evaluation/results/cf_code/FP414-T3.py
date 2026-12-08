import threading

def s1(robot_list):
    # robot_list = [robot1]
    # SubTask 1: Move SoapBar to Sink
    # 1: Go to the SoapBar using robot1.
    GoToObject(robot_list[0], 'SoapBar')
    # 2: Pick up the SoapBar using robot1.
    PickupObject(robot_list[0], 'SoapBar')
    # 3: Go to the Sink using robot1.
    GoToObject(robot_list[0], 'Sink')
    # 4: Put the SoapBar in the Sink using robot1.
    PutObject(robot_list[0], 'SoapBar', 'Sink')

def s2(robot_list):
    # robot_list = [robot2]
    # SubTask 2: Move ScrubBrush to Sink
    # 1: Go to the ScrubBrush using robot2.
    GoToObject(robot_list[0], 'ScrubBrush')
    # 2: Pick up the ScrubBrush using robot2.
    PickupObject(robot_list[0], 'ScrubBrush')
    # 3: Go to the Sink using robot2.
    GoToObject(robot_list[0], 'Sink')
    # 4: Put the ScrubBrush in the Sink using robot2.
    PutObject(robot_list[0], 'ScrubBrush', 'Sink')

# Perform SubTask 1 with robot1 and SubTask 2 with robot2 in parallel
task1_thread = threading.Thread(target=s1, args=([robots[0]],))
task2_thread = threading.Thread(target=s2, args=([robots[1]],))

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()
# Both subtasks complete