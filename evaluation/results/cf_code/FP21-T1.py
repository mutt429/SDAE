# TASK ALLOCATION
# Robot1 has 13 skills and mass capacity 100.
# Only 1 robot is available, so no team formation is possible.
# SubTask 1 (s1) requires: GoToObject, PickupObject, PutObject.
# Robot1 possesses all required skills -> skill constraint satisfied.
# Mug mass = 1.0 <= Robot1 mass capacity = 100 -> mass constraint satisfied.
# No teams required. Single subtask, so execution is sequential.
# SubTask 1 is assigned to Robot1.

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Move the Mug to the CoffeeMachine
    # 1: Go to the Mug using robot1.
    GoToObject(robot_list[0], 'Mug')
    # 2: Pick up the Mug using robot1.
    PickupObject(robot_list[0], 'Mug')
    # 3: Go to the CoffeeMachine using robot1.
    GoToObject(robot_list[0], 'CoffeeMachine')
    # 4: Put the Mug on the CoffeeMachine using robot1.
    PutObject(robot_list[0], 'Mug', 'CoffeeMachine')

# Execute SubTask 1 using Robot1 (sequential, single robot)
s1([robots[0]])