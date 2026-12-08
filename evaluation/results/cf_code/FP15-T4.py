# TASK ALLOCATION
# Both robots share identical skill sets (13 skills each), so allocation is
# driven by mass capacity. Potato mass = 0.18.
# robot1 mass_capacity = 5.0  -> can handle Potato (0.18)  ✅
# robot2 mass_capacity = 0.02 -> cannot handle Potato (0.18) ❌
# No team required: robot1 alone meets all skill + mass requirements.
# SubTask 2 depends on SubTask 1 (Potato must be picked up before being put in Fridge),
# so the subtasks are SEQUENTIAL. robot1 performs s1 then s2 serially.
# Minimum number of robots used = 1 (robot1). robot2 is idle.

def s1(robot):
    # 0: SubTask 1: Microwave the Potato
    # 1: Go to the Microwave using robot1.
    GoToObject(robot, 'Microwave')
    # 2: Open the Microwave using robot1.
    OpenObject(robot, 'Microwave')
    # 3: Go to the Potato using robot1.
    GoToObject(robot, 'Potato')
    # 4: Pick up the Potato using robot1.
    PickupObject(robot, 'Potato')
    # 5: Go to the Microwave using robot1.
    GoToObject(robot, 'Microwave')
    # 6: Put the Potato in the Microwave using robot1.
    PutObject(robot, 'Potato', 'Microwave')
    # 7: Close the Microwave using robot1.
    CloseObject(robot, 'Microwave')
    # 8: Switch on the Microwave using robot1.
    SwitchOn(robot, 'Microwave')
    # 9: Wait for the Potato to cook using robot1.
    time.sleep(5)
    # 10: Switch off the Microwave using robot1.
    SwitchOff(robot, 'Microwave')
    # 11: Open the Microwave using robot1.
    OpenObject(robot, 'Microwave')
    # 12: Pick up the cooked Potato using robot1.
    PickupObject(robot, 'Potato')

def s2(robot):
    # 0: SubTask 2: Put the Potato in the Fridge
    # 1: Go to the Fridge using robot1.
    GoToObject(robot, 'Fridge')
    # 2: Open the Fridge using robot1.
    OpenObject(robot, 'Fridge')
    # 3: Put the Potato in the Fridge using robot1.
    PutObject(robot, 'Potato', 'Fridge')
    # 4: Close the Fridge using robot1.
    CloseObject(robot, 'Fridge')

# Execute SubTask 1 with robot1
s1(robots[0])

# Execute SubTask 2 with robot1 (sequential dependency: s1 -> s2)
s2(robots[0])

# Task microwave the potato and put it in the fridge is done