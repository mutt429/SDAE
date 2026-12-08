import threading

def s1(robot):
    # 0: SubTask 1: Put Apple in Fridge
    # 1: Go to the Apple using robot1.
    GoToObject(robot, 'Apple')
    # 2: Pick up the Apple using robot1.
    PickupObject(robot, 'Apple')
    # 3: Go to the Fridge using robot1.
    GoToObject(robot, 'Fridge')
    # 4: Open the Fridge using robot1.
    OpenObject(robot, 'Fridge')
    # 5: Put the Apple in the Fridge using robot1.
    PutObject(robot, 'Apple', 'Fridge')
    # 6: Close the Fridge using robot1.
    CloseObject(robot, 'Fridge')

def s2(robot):
    # 0: SubTask 2: Switch off the LightSwitch
    # 1: Go to the LightSwitch using robot2.
    GoToObject(robot, 'LightSwitch')
    # 2: Switch off the LightSwitch using robot2.
    SwitchOff(robot, 'LightSwitch')

# SubTask 1 assigned to robot1, SubTask 2 assigned to robot2
# Both subtasks are independent -> execute in parallel
task1_thread = threading.Thread(target=s1, args=(robots[0],))   # robot1
task2_thread = threading.Thread(target=s2, args=(robots[1],))   # robot2

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()