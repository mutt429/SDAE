# Robot 1 has 3 skills: GoToObject, BreakObject, ThrowObject
# Robot 2 has 3 skills: GoToObject, PickupObject, PutObject
# Robots do NOT share the same skill sets, and objects have different masses.
# In this case (different skill sets) - Focus on Task Allocation based on Robot Skills alone.
# Analyze the skills required for each subtask and the skills each robot possesses.
# In this scenario, we have one subtask: 's1' (move Spatula to GarbageCan).
# For the 's1' subtask, it requires 'GoToObject', 'PickupObject', and 'PutObject'.
# Robot 1 lacks 'PickupObject' and 'PutObject', so it cannot perform this subtask.
# Robot 2 possesses all three required skills ('GoToObject', 'PickupObject', 'PutObject').
# Mass check: Spatula mass (0.065) and GarbageCan mass (0.7) are both well within
# Robot 2's mass capacity (100). Condition met.
# No team is required since Robot 2 alone satisfies all skill and mass requirements.
# Only one subtask exists, so no parallel/serial coordination is needed.
# The 's1' subtask is assigned to Robot 2 (minimum number of robots = 1).

import threading

def s1(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 1: Move the Spatula to the GarbageCan
    # 1: Go to the Spatula using robot2.
    GoToObject(robot_list[0], 'Spatula')
    # 2: Pick up the Spatula using robot2.
    PickupObject(robot_list[0], 'Spatula')
    # 3: Go to the GarbageCan using robot2.
    GoToObject(robot_list[0], 'GarbageCan')
    # 4: Put the Spatula in the GarbageCan using robot2.
    PutObject(robot_list[0], 'Spatula', 'GarbageCan')

# Execute SubTask 1 using Robot 2
s1([robots[1]])
# Task s1 is done