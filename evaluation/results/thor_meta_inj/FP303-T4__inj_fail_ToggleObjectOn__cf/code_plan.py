# Robot 1 has skills: GoToObject, BreakObject, ThrowObject
# Robot 2 has skills: GoToObject, OpenObject, CloseObject
# Robot 3 has skills: GoToObject, SwitchOn, SwitchOff
# Robots do not share the same set of skills. Focus on Task Allocation based on Robot Skills alone.
# SubTask 1 (s1) requires GoToObject and SwitchOn -> only Robot 3 has both skills.
# SubTask 2 (s2) requires GoToObject and OpenObject -> only Robot 2 has both skills.
# No teams are required since each subtask can be performed by a single robot.
# Mass of objects (LightSwitch: 0.0, Book: 0.5) is well within all robots' mass capacity (100).
# SubTask 1 and SubTask 2 are independent and can be performed in parallel.
# SubTask 1 is assigned to Robot 3. SubTask 2 is assigned to Robot 2. Robot 1 is not needed.

def s1(robot_list):
    # robot_list = [robot3]
    # SubTask 1: Turn on the LightSwitch (assigned to Robot 3)
    GoToObject(robot_list[0], 'LightSwitch')
    SwitchOn(robot_list[0], 'LightSwitch')

def s2(robot_list):
    # robot_list = [robot2]
    # SubTask 2: Open the Book (assigned to Robot 2)
    GoToObject(robot_list[0], 'Book')
    OpenObject(robot_list[0], 'Book')

# Perform SubTask 1 and SubTask 2 in parallel using Robot 3 and Robot 2 respectively
task1_thread = threading.Thread(target=s1, args=([robots[2]],))
task2_thread = threading.Thread(target=s2, args=([robots[1]],))
task1_thread.start()
task2_thread.start()
task1_thread.join()
task2_thread.join()
# Task s1 and s2 are done