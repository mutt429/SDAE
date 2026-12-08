def s1(robot_list):
    GoToObject(robot_list[0], 'Mug')
    PickupObject(robot_list[0], 'Mug')
    GoToObject(robot_list[0], 'CoffeeMachine')
    PutObject(robot_list[0], 'Mug', 'CoffeeMachine')

s1([robots[0]])