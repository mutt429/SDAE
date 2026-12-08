def fill_water_in_bathtub(robot_list):
    # robot_list = [robot1]
    # 0: SubTask 1: Fill water in the Bathtub
    # 1: Go to the Bathtub using robot1.
    GoToObject(robot_list[0], 'Bathtub')
    # 2: Switch on the Faucet to fill the Bathtub with water using robot1.
    SwitchOn(robot_list[0], 'Faucet')
    # 3: Wait for a while to let the Bathtub fill with water.
    time.sleep(5)
    # 4: Switch off the Faucet using robot1.
    SwitchOff(robot_list[0], 'Faucet')

# Execute SubTask 1 with robot1
fill_water_in_bathtub([robots[0]])

# Task fill water in the Bathtub is done