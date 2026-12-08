import threading

def s1(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 1: Put the Plunger in the Cabinet
    # 1: Go to the Plunger using robot2.
    GoToObject(robot_list[0], 'Plunger')
    # 2: Pick up the Plunger using robot2.
    PickupObject(robot_list[0], 'Plunger')
    # 3: Go to the Cabinet using robot2.
    GoToObject(robot_list[0], 'Cabinet')
    # 4: Put the Plunger in the Cabinet using robot2.
    PutObject(robot_list[0], 'Plunger', 'Cabinet')

def s2(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 2: Switch off the LightSwitch
    # 1: Go to the LightSwitch using robot1.
    GoToObject(robot_list[0], 'LightSwitch')
    # 2: Switch off the LightSwitch using robot1.
    SwitchOff(robot_list[0], 'LightSwitch')

# SubTask 1 assigned to robot2 (has GoToObject, PickupObject, PutObject)
# SubTask 2 assigned to robot1 (has GoToObject, SwitchOff)
# Subtasks are independent -> execute in parallel

task1_thread = threading.Thread(target=s1, args=([robots[1]],))  # robot2
task2_thread = threading.Thread(target=s2, args=([robots[0]],))  # robot1

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()