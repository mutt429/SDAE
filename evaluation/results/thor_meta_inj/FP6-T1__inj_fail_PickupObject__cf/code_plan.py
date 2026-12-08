# Robot 1, 2, and 3 all have 13 skills (identical skill sets) and identical mass capacity (100).
# All robots share the same set and number of skills, and objects have different masses.
# In this case where all robots have same skills and objects have different mass - Focus on Task Allocation based on Mass alone.
# Analyze the mass required for each object being manipulated by the 'PickupObject' skill, and the mass capacity each robot possesses.
# In this scenario, we have one main subtask: 's1' (Slice the Tomato).
# For the 's1' subtask, the heaviest object picked up is the Knife with mass 0.18.
# Hence the subtask can be performed by any robot with mass capacity >= 0.18.
# In this case, Robot 1 has mass capacity 100 >= 0.18. (Robots 2 and 3 also qualify.)
# No teams are required since the subtask can be performed by an individual robot.
# The 's1' subtask is assigned to Robot 1.
# Since there is only one subtask, it is performed sequentially (no parallelism possible).

def s1(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Slice the Tomato
    # 1: Go to the Knife using robot1.
    GoToObject(robot_list[0], 'Knife')
    # 2: Pick up the Knife using robot1.
    PickupObject(robot_list[0], 'Knife')
    # 3: Go to the Tomato using robot1.
    GoToObject(robot_list[0], 'Tomato')
    # 4: Slice the Tomato using robot1.
    SliceObject(robot_list[0], 'Tomato')
    # 5: Go to the CounterTop using robot1.
    GoToObject(robot_list[0], 'CounterTop')
    # 6: Put the Knife back on the CounterTop using robot1.
    PutObject(robot_list[0], 'Knife', 'CounterTop')

# Execute SubTask 1 using Robot 1
s1([robots[0]])
# Task slice the tomato is done