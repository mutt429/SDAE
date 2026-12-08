# SubTask 1: s1 - assigned to robot1 (has GoToObject, PickupObject, SliceObject)
def s1(robot):
    GoToObject(robot, 'Knife')
    PickupObject(robot, 'Knife')
    GoToObject(robot, 'Apple')
    SliceObject(robot, 'Apple')

# SubTask 2: s2 - assigned to robot2 (has GoToObject, PickupObject, PutObject)
def s2(robot):
    GoToObject(robot, 'Apple')
    PickupObject(robot, 'Apple')
    GoToObject(robot, 'GarbageCan')
    PutObject(robot, 'Apple', 'GarbageCan')

# Sequential execution: s2 depends on s1 (Apple must be sliced before being thrown away)
s1(robots[0])   # robot1 performs s1
s2(robots[1])   # robot2 performs s2 after s1 completes