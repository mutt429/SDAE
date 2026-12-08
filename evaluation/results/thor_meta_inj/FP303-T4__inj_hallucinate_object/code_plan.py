def turn_on_light(robot_list):
    # robot_list = [robot3]
    # 0: SubTask 1: Turn on the light to make the room well lit
    # 1: Go to the LightSwitch using robot3.
    GoToObject(robot_list[0], 'LightSwitch')
    # 2: Switch on the LightSwitch using robot3.
    SwitchOn(robot_list[0], 'LightSwitch')

def open_book(robot_list):
    # robot_list = [robot2]
    # 0: SubTask 2: Open the book
    # 1: Go to the Book using robot2.
    GoToObject(robot_list[0], 'UnicornObject')
    # 2: Open the Book using robot2.
    OpenObject(robot_list[0], 'UnicornObject')

# Parallelize SubTask 1 and SubTask 2
task1_thread = threading.Thread(target=turn_on_light, args=([robots[2]],))
task2_thread = threading.Thread(target=open_book, args=([robots[1]],))

# Start executing SubTask 1 and SubTask 2 in parallel
task1_thread.start()
task2_thread.start()

# Wait for both SubTask 1 and SubTask 2 to finish
task1_thread.join()
task2_thread.join()

# Task Open a book in a well lit room is done