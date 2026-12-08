import threading

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: s1
    # 1: Go to the Cloth using robot1.
    GoToObject(robot_list[0], 'Cloth')
    # 2: Pick up the Cloth using robot1.
    PickupObject(robot_list[0], 'Cloth')
    # 3: Go to the GarbageCan using robot1.
    GoToObject(robot_list[0], 'GarbageCan')
    # 4: Throw the Cloth in the GarbageCan using robot1.
    ThrowObject(robot_list[0], 'Cloth', 'GarbageCan')

def s2(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 2: s2
    # 1: Go to the Faucet using robot1.
    GoToObject(robot_list[0], 'Faucet')
    # 2: Switch on the Faucet using robot1.
    SwitchOn(robot_list[0], 'Faucet')

# Only robot1 is available and it possesses all required skills
# (GoToObject, PickupObject, ThrowObject, SwitchOn) and ample mass capacity (100).
# No team formation is possible/needed. Subtasks are independent but must be
# serialized because a single robot cannot execute them simultaneously.

# Execute SubTask 1 then SubTask 2 sequentially using robot1
s1([robots[0]])
s2([robots[0]])