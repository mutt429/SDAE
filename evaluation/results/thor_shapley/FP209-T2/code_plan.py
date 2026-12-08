def s1(robot_list):
    GoToObject(robot_list[0], 'Vase')
    BreakObject(robot_list[0], 'Vase')

def s2(robot_list):
    GoToObject(robot_list[0], 'Television')
    SwitchOn(robot_list[0], 'Television')

t0_0 = threading.Thread(target=s1, args=([robots[0]],))
t0_1 = threading.Thread(target=s2, args=([robots[1]],))
t0_0.start()
t0_1.start()
t0_0.join()
t0_1.join()