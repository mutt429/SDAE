def s1(robot_list):
    GoToObject(robot_list[0], 'BaseballBat')
    PickupObject(robot_list[0], 'BaseballBat')
    GoToObject(robot_list[0], 'Bed')
    PutObject(robot_list[0], 'BaseballBat', 'Bed')

def s2(robot_list):
    GoToObject(robot_list[0], 'TennisRacket')
    PickupObject(robot_list[0], 'TennisRacket')
    GoToObject(robot_list[0], 'Bed')
    PutObject(robot_list[0], 'TennisRacket', 'Bed')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()