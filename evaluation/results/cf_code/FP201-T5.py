# Robot 1, 2, 3 each have 3 skills but different skill sets.
# All robots share the same mass capacity (100) and the Laptop mass (2.3) is within capacity.
# Since robots have different skill sets, focus on Task Allocation based on Robot Skills alone.
# SubTask 1 (s1) requires GoToObject + OpenObject -> only robot3 has these skills.
# SubTask 2 (s2) requires GoToObject + SwitchOn -> only robot1 has these skills.
# No teams required; each subtask is handled by a single capable robot.
# The subtasks are independent (different robots, no dependency) -> perform in parallel.

def s1(robot_list):
    # robot_list = [robot3]
    # 0: SubTask 1: Go to and open the Laptop
    # 1: Go to the Laptop using robot3.
    GoToObject(robot_list[0], 'Laptop')
    # 2: Open the Laptop using robot3.
    OpenObject(robot_list[0], 'Laptop')

def s2(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 2: Go to and switch on the Laptop
    # 1: Go to the Laptop using robot1.
    GoToObject(robot_list[0], 'Laptop')
    # 2: Switch on the Laptop using robot1.
    SwitchOn(robot_list[0], 'Laptop')

# Perform SubTask 1 and SubTask 2 in parallel
task1_thread = threading.Thread(target=s1, args=([robots[2]],))   # assigned to robot3
task2_thread = threading.Thread(target=s2, args=([robots[0]],))   # assigned to robot1

task1_thread.start()
task2_thread.start()
task1_thread.join()
task2_thread.join()