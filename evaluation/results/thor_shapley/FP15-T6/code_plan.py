def s1(robot_list):
    GoToObject(robot_list[0], 'Mug')
    PickupObject(robot_list[0], 'Mug')
    GoToObject(robot_list[0], 'CoffeeMachine')
    PutObject(robot_list[0], 'Mug', 'CoffeeMachine')

def s2(robot_list):
    GoToObject(robot_list[0], 'CoffeeMachine')
    SwitchOn(robot_list[0], 'CoffeeMachine')

s1([robots[0]])
s2([robots[2]])