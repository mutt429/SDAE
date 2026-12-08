def s1(robot_list):
    GoToObject(robot_list[0], 'SoapBar')
    PickupObject(robot_list[0], 'SoapBar')
    GoToObject(robot_list[0], 'Sink')
    PutObject(robot_list[0], 'SoapBar', 'Sink')

def s2(robot_list):
    GoToObject(robot_list[0], 'ScrubBrush')
    PickupObject(robot_list[0], 'ScrubBrush')
    GoToObject(robot_list[0], 'Sink')
    PutObject(robot_list[0], 'ScrubBrush', 'Sink')

s1([robots[0]])
s2([robots[1]])