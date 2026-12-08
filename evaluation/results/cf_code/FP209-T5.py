# SubTask 1: s1 — assigned to team of robot1 and robot2
# (combined mass capacity 1.3 >= Vase mass 1.0)
def s1(robot_list):
    # robot_list = [robot1, robot2]
    # 1: Go to the Vase using robot1 and robot2 together.
    GoToObject(robot_list, 'Vase')
    # 2: Pick up the Vase using robot1 and robot2 together.
    PickupObject(robot_list, 'Vase')   # combined capacity 0.4 + 0.9 = 1.3 >= 1.0
    # 3: Go to the Sofa using robot1 and robot2 together.
    GoToObject(robot_list, 'Sofa')
    # 4: Put the Vase on the Sofa using robot1 and robot2 together.
    PutObject(robot_list, 'Vase', 'Sofa')

# Execute SubTask 1 with team of robot1 and robot2
s1([robots[0], robots[1]])
# Task move the vase to the sofa is done