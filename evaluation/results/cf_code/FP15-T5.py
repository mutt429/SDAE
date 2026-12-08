import threading
import time

def s1(robot_list):
    # robot_list = [robot3]
    # 0: SubTask 1: Put Egg on Plate
    # 1: Go to the Egg using robot3.
    GoToObject(robot_list[0], 'Egg')
    # 2: Pick up the Egg using robot3.
    PickupObject(robot_list[0], 'Egg')
    # 3: Go to the Plate using robot3.
    GoToObject(robot_list[0], 'Plate')
    # 4: Put the Egg on the Plate using robot3.
    PutObject(robot_list[0], 'Egg', 'Plate')

def s2(robot_list):
    # robot_list = [robot3]
    # 0: SubTask 2: Put Tomato on Plate
    # 1: Go to the Tomato using robot3.
    GoToObject(robot_list[0], 'Tomato')
    # 2: Pick up the Tomato using robot3.
    PickupObject(robot_list[0], 'Tomato')
    # 3: Go to the Plate using robot3.
    GoToObject(robot_list[0], 'Plate')
    # 4: Put the Tomato on the Plate using robot3.
    PutObject(robot_list[0], 'Tomato', 'Plate')

def s3(robot_list):
    # robot_list = [robot1, robot3]
    # robot1: OpenObject, CloseObject
    # robot3: PickupObject, PutObject
    # 0: SubTask 3: Put Plate in Microwave
    # 1: Go to the Plate using robot3.
    GoToObject(robot_list[1], 'Plate')
    # 2: Pick up the Plate using robot3.
    PickupObject(robot_list[1], 'Plate')
    # 3: Go to the Microwave using robot3.
    GoToObject(robot_list[1], 'Microwave')
    # 4: Open the Microwave using robot1.
    OpenObject(robot_list[0], 'Microwave')
    # 5: Put the Plate in the Microwave using robot3.
    PutObject(robot_list[1], 'Plate', 'Microwave')
    # 6: Close the Microwave using robot1.
    CloseObject(robot_list[0], 'Microwave')

# Execute SubTask 1 (robot3)
s1([robots[2]])

# Execute SubTask 2 (robot3, sequential after s1 since same robot)
s2([robots[2]])

# Execute SubTask 3 (team: robot1 + robot3, after s1 & s2 complete)
s3([robots[0], robots[2]])

# Task put egg and tomato on plate then plate in microwave is done