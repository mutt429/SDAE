import threading

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Move BaseballBat to Bed
    # 1: Go to the BaseballBat using robot1.
    GoToObject(robot_list[0], 'BaseballBat')
    # 2: Pick up the BaseballBat using robot1.
    PickupObject(robot_list[0], 'BaseballBat')
    # 3: Go to the Bed using robot1.
    GoToObject(robot_list[0], 'Bed')
    # 4: Put the BaseballBat on the Bed using robot1.
    PutObject(robot_list[0], 'BaseballBat', 'Bed')

def s2(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 2: Move TennisRacket to Bed
    # 1: Go to the TennisRacket using robot2.
    GoToObject(robot_list[0], 'TennisRacket')
    # 2: Pick up the TennisRacket using robot2.
    PickupObject(robot_list[0], 'TennisRacket')
    # 3: Go to the Bed using robot2.
    GoToObject(robot_list[0], 'Bed')
    # 4: Put the TennisRacket on the Bed using robot2.
    PutObject(robot_list[0], 'TennisRacket', 'Bed')

# SubTask 1 -> Robot 1, SubTask 2 -> Robot 2 (parallel execution)
task1_thread = threading.Thread(target=s1, args=([robots[0]],))
task2_thread = threading.Thread(target=s2, args=([robots[1]],))
task1_thread.start()
task2_thread.start()
task1_thread.join()
task2_thread.join()