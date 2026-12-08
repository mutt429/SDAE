import threading

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Put Watch in Drawer
    # 1: Go to the Watch using robot1.
    GoToObject(robot_list[0], 'Watch')
    # 2: Pick up the Watch using robot1.
    PickupObject(robot_list[0], 'Watch')
    # 3: Go to the Drawer using robot1.
    GoToObject(robot_list[0], 'Drawer')
    # 4: Open the Drawer using robot1.
    OpenObject(robot_list[0], 'Drawer')
    # 5: Put the Watch in the Drawer using robot1.
    PutObject(robot_list[0], 'Watch', 'Drawer')

def s2(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 2: Put KeyChain in Drawer
    # 1: Go to the KeyChain using robot2.
    GoToObject(robot_list[0], 'KeyChain')
    # 2: Pick up the KeyChain using robot2.
    PickupObject(robot_list[0], 'KeyChain')
    # 3: Go to the Drawer using robot2.
    GoToObject(robot_list[0], 'Drawer')
    # 4: Open the Drawer using robot2.
    OpenObject(robot_list[0], 'Drawer')
    # 5: Put the KeyChain in the Drawer using robot2.
    PutObject(robot_list[0], 'KeyChain', 'Drawer')

# Execute SubTask 1 with robot1 (mass 100 >= 0.07, has all required skills)
# Execute SubTask 2 with robot2 (mass 100 >= 0.075, has all required skills)
# Subtasks are independent -> perform in parallel
task1_thread = threading.Thread(target=s1, args=([robots[0]],))
task2_thread = threading.Thread(target=s2, args=([robots[1]],))

task1_thread.start()
task2_thread.start()

task1_thread.join()
task2_thread.join()

# Task put watch and keychain in drawer is done