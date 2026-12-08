import math
import re
import shutil
import subprocess
import time
import threading
import cv2
import numpy as np
from ai2thor.controller import Controller
from scipy.spatial import distance
from typing import Tuple
from collections import deque
import random
import os
from glob import glob

def closest_node(node, nodes, no_robot, clost_node_location):
    crps = []
    distances = distance.cdist([node], nodes)[0]
    dist_indices = np.argsort(np.array(distances))
    for i in range(no_robot):
        pos_index = dist_indices[(i * 5) + clost_node_location[i]]
        crps.append (nodes[pos_index])
    return crps

def distance_pts(p1: Tuple[float, float, float], p2: Tuple[float, float, float]):
    return ((p1[0] - p2[0]) ** 2 + (p1[2] - p2[2]) ** 2) ** 0.5

def generate_video():
    frame_rate = 5
    # input_path, prefix, char_id=0, image_synthesis=['normal'], frame_rate=5
    cur_path = os.path.dirname(__file__) + "/*/"
    for imgs_folder in glob(cur_path, recursive = False):
        view = imgs_folder.split('/')[-2]
        if not os.path.isdir(imgs_folder):
            print("The input path: {} you specified does not exist.".format(imgs_folder))
        else:
            command_set = ['ffmpeg', '-i',
                                '{}/img_%05d.png'.format(imgs_folder), 
                                '-framerate', str(frame_rate),
                                '-pix_fmt', 'yuv420p',
                                '{}/video_{}.mp4'.format(os.path.dirname(__file__), view)]
            subprocess.call(command_set)
        



robots = [{'name': 'robot1', 'skills': ['GoToObject', 'OpenObject', 'CloseObject', 'BreakObject', 'SliceObject', 'SwitchOn', 'SwitchOff', 'PickupObject', 'PutObject', 'DropHandObject', 'ThrowObject', 'PushObject', 'PullObject'], 'mass': 100}, {'name': 'robot2', 'skills': ['GoToObject', 'OpenObject', 'CloseObject', 'BreakObject', 'SliceObject', 'SwitchOn', 'SwitchOff', 'PickupObject', 'PutObject', 'DropHandObject', 'ThrowObject', 'PushObject', 'PullObject'], 'mass': 100}, {'name': 'robot3', 'skills': ['GoToObject', 'OpenObject', 'CloseObject', 'BreakObject', 'SliceObject', 'SwitchOn', 'SwitchOff', 'PickupObject', 'PutObject', 'DropHandObject', 'ThrowObject', 'PushObject', 'PullObject'], 'mass': 100}]

floor_no = 6


ground_truth = [{'name': 'Tomato', 'contains': [], 'state': 'SLICED'}]
no_trans_gt = 0
max_trans = 0


total_exec = 0
success_exec = 0
nav_failures = []   # (robot_name, dest_obj) pairs recorded when navigation bails out

# resolution knob: original 1000x1000 (video-grade frames). Metrics do not
# depend on resolution; set SMARTLLM_RES=300 for fast headless runs.
try:
    _RES = int(os.environ.get("SMARTLLM_RES", "1000"))
except Exception:
    _RES = 1000

c = Controller( height=_RES, width=_RES)
c.reset("FloorPlan" + str(floor_no)) 
no_robot = len(robots)

# initialize n agents into the scene
multi_agent_event = c.step(dict(action='Initialize', agentMode="default", snapGrid=False, gridSize=0.5, rotateStepDegrees=20, visibilityDistance=100, fieldOfView=90, agentCount=no_robot))

# add a top view camera
event = c.step(action="GetMapViewCameraProperties")
event = c.step(action="AddThirdPartyCamera", **event.metadata["actionReturn"])

# get reachabel positions
reachable_positions_ = c.step(action="GetReachablePositions").metadata["actionReturn"]
reachable_positions = positions_tuple = [(p["x"], p["y"], p["z"]) for p in reachable_positions_]

# randomize postions of the agents
# (seeded via SMARTLLM_SEED so physical-execution runs are reproducible)
try:
    random.seed(int(os.environ.get("SMARTLLM_SEED", "0")))
except Exception:
    random.seed(0)
for i in range (no_robot):
    init_pos = random.choice(reachable_positions_)
    c.step(dict(action="Teleport", position=init_pos, agentId=i))
    
objs = list([obj["objectId"] for obj in c.last_event.metadata["objects"]])
# print (objs)
    
# x = c.step(dict(action="RemoveFromScene", objectId='Lettuce|+01.11|+00.83|-01.43'))
#c.step({"action":"InitialRandomSpawn", "excludedReceptacles":["Microwave", "Pan", "Chair", "Plate", "Fridge", "Cabinet", "Drawer", "GarbageCan"]})
# c.step({"action":"InitialRandomSpawn", "excludedReceptacles":["Cabinet", "Drawer", "GarbageCan"]})

action_queue = []

task_over = False

recp_id = None

# ---- headless guard ----
# cv2.imshow / cv2.waitKey require a GUI backend; on headless servers the Qt
# plugin aborts the whole process. Visualization is a side effect only
# (frames are still written to disk via cv2.imwrite), so we no-op the GUI
# calls unless SMARTLLM_HEADLESS=0 is explicitly set.
import os as _os
_HEADLESS = _os.environ.get("SMARTLLM_HEADLESS", "1") == "1"

# meta-validation hook: comma-separated skill names that the executor is forced
# to fail (action accepted, executor faults). Empty by default -- normal
# experiments are unaffected.
_INJECT_FAIL = set(x for x in _os.environ.get("INJECT_FAIL_SKILLS", "").split(",") if x)

def _imshow(win, img):
    if not _HEADLESS:
        cv2.imshow(win, img)

def _waitkey(ms):
    if not _HEADLESS:
        return cv2.waitKey(ms) & 0xFF
    return -1

for i in range (no_robot):
    multi_agent_event = c.step(action="LookDown", degrees=35, agentId=i)
    # c.step(action="LookUp", degrees=30, 'agent_id':i)

# Robust module path: __file__ is cleared from module globals during
# interpreter shutdown; the exec_actions thread used to hit
# "name '__file__' is not defined" on every frame save once the main
# thread died, starving the action counters and hanging the rollout.
_HERE = os.path.dirname(__file__) if "__file__" in globals() else os.getcwd()

def exec_actions():
    global total_exec, success_exec
    # delete if current output already exist
    cur_path = _HERE + "/*/"
    for x in glob(cur_path, recursive = True):
        shutil.rmtree (x)
    
    # create new folders to save the images from the agents
    for i in range(no_robot):
        folder_name = "agent_" + str(i+1)
        folder_path = _HERE + "/" + folder_name
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)
    
    # create folder to store the top view images
    folder_name = "top_view"
    folder_path = _HERE + "/" + folder_name
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
    
    img_counter = 0
    multi_agent_event = None
    
    while not task_over:
        if len(action_queue) > 0:
            # NOTE: the whole body is guarded so a single bad action (e.g. an
            # invalid objectId or a THOR-side error) can never kill this
            # consumer thread; a dead consumer = the main-thread navigation
            # loops spin forever (the original multi-agent hang).
            try:
                act = action_queue[0]
                if act['action'] in _INJECT_FAIL:
                    # injected execution fault (meta-validation): the action is
                    # issued but the executor fails it -- attempted-and-failed,
                    # no simulator step
                    total_exec += 1
                    print ("INJECTED EXEC FAULT:", act['action'])
                elif act['action'] == 'ObjectNavExpertAction':
                    multi_agent_event = c.step(dict(action=act['action'], position=act['position'], agentId=act['agent_id']))
                    next_action = multi_agent_event.metadata['actionReturn']

                    if next_action != None:
                        multi_agent_event = c.step(action=next_action, agentId=act['agent_id'], forceAction=True)
                
                elif act['action'] == 'MoveAhead':
                    multi_agent_event = c.step(action="MoveAhead", agentId=act['agent_id'])
                    
                elif act['action'] == 'MoveBack':
                    multi_agent_event = c.step(action="MoveBack", agentId=act['agent_id'])
                        
                elif act['action'] == 'RotateLeft':
                    multi_agent_event = c.step(action="RotateLeft", degrees=act['degrees'], agentId=act['agent_id'])
                    
                elif act['action'] == 'RotateRight':
                    multi_agent_event = c.step(action="RotateRight", degrees=act['degrees'], agentId=act['agent_id'])
                    
                elif act['action'] == 'PickupObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="PickupObject", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
 
                elif act['action'] == 'PutObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="PutObject", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
 
                elif act['action'] == 'ToggleObjectOn':
                    total_exec += 1
                    multi_agent_event = c.step(action="ToggleObjectOn", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    # idempotent toggle: if the object is already in the target
                    # state, THOR refuses with "can't toggle object on if it's
                    # already on!" -- the action's intent is already satisfied,
                    # so count it as a success, not a failure (diagnosed on
                    # FloorPlan303 where the only LightSwitch starts toggled on)
                    if multi_agent_event.metadata['errorMessage'] != "" and "already on" not in multi_agent_event.metadata['errorMessage']:
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1

                elif act['action'] == 'ToggleObjectOff':
                    total_exec += 1
                    multi_agent_event = c.step(action="ToggleObjectOff", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    # idempotent toggle: see ToggleObjectOn note above
                    if multi_agent_event.metadata['errorMessage'] != "" and "already off" not in multi_agent_event.metadata['errorMessage']:
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
                    
                elif act['action'] == 'OpenObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="OpenObject", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
 
                    
                elif act['action'] == 'CloseObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="CloseObject", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
                        
                elif act['action'] == 'SliceObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="SliceObject", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
                        
                elif act['action'] == 'ThrowObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="ThrowObject", moveMagnitude=7, agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
                        
                elif act['action'] == 'BreakObject':
                    total_exec += 1
                    multi_agent_event = c.step(action="BreakObject", objectId=act['objectId'], agentId=act['agent_id'], forceAction=True)
                    if multi_agent_event.metadata['errorMessage'] != "":
                        print (multi_agent_event.metadata['errorMessage'])
                    else:
                        success_exec += 1
 
                
                elif act['action'] == 'Done':
                    multi_agent_event = c.step(action="Done")
                    
                if multi_agent_event is not None:
                    for i,e in enumerate(multi_agent_event.events):
                        _imshow('agent%s' % i, e.cv2img)
                        f_name = _HERE + "/agent_" + str(i+1) + "/img_" + str(img_counter).zfill(5) + ".png"
                        cv2.imwrite(f_name, e.cv2img)
                    try:
                        top_view_rgb = cv2.cvtColor(c.last_event.events[0].third_party_camera_frames[-1], cv2.COLOR_BGR2RGB)
                        _imshow('Top View', top_view_rgb)
                        f_name = _HERE + "/top_view/img_" + str(img_counter).zfill(5) + ".png"
                        cv2.imwrite(f_name, top_view_rgb)
                    except Exception as _tv:
                        print ("top-view frame skipped:", _tv)
                    if _waitkey(25) & 0xFF == ord('q'):
                        break
                    
            except Exception as e:
                print ("exec_actions error (action skipped):", e)
                
            img_counter += 1    
            action_queue.pop(0)
       
actions_thread = threading.Thread(target=exec_actions, daemon=True)
actions_thread.start()

def GoToObject(robots, dest_obj):
    global recp_id
    
    # check if robots is a list
    
    if not isinstance(robots, list):
        # convert robot to a list
        robots = [robots]
    no_agents = len (robots)
    # robots distance to the goal 
    dist_goals = [10.0] * len(robots)
    prev_dist_goals = [10.0] * len(robots)
    count_since_update = [0] * len(robots)
    clost_node_location = [0] * len(robots)
    
    # list of objects in the scene and their centers
    objs = list([obj["objectId"] for obj in c.last_event.metadata["objects"]])
    objs_center = list([obj["axisAlignedBoundingBox"]["center"] for obj in c.last_event.metadata["objects"]])
    if "|" in dest_obj:
        # obj alredy given
        dest_obj_id = dest_obj
        pos_arr = dest_obj_id.split("|")
        dest_obj_center = {'x': float(pos_arr[1]), 'y': float(pos_arr[2]), 'z': float(pos_arr[3])}
    else:
        dest_obj_id = None
        dest_obj_center = None
        for idx, obj in enumerate(objs):

            match = re.match(dest_obj, obj)
            if match is not None:
                dest_obj_id = obj
                dest_obj_center = objs_center[idx]
                if dest_obj_center != {'x': 0.0, 'y': 0.0, 'z': 0.0}:
                    break # find the first instance

    if dest_obj_id is None:
        # no scene object matched the plan's name: fail this action
        # gracefully (counted as a failed action) instead of raising
        # UnboundLocalError and killing the whole rollout
        print ("GOBJECT NOT FOUND: " + str(dest_obj))
        return
    print ("Going to ", dest_obj_id, dest_obj_center)
        
    dest_obj_pos = [dest_obj_center['x'], dest_obj_center['y'], dest_obj_center['z']] 
    
    # closest reachable position for each robot
    # all robots cannot reach the same spot 
    # differt close points needs to be found for each robot
    crp = closest_node(dest_obj_pos, reachable_positions, no_agents, clost_node_location)
    
    goal_thresh = 0.25
    # robust navigation loop (v3): a robot is "stalled" only when it fails to
    # set a new best distance-to-goal for STALL_LIMIT ticks — immune to both
    # in-place rotation (legit expert behavior) and oscillation (move/counter-
    # move cycles that reset naive delta counters). Stalled robots switch to
    # the next reachable goal node; after MAX_NODE_TRIES different nodes the
    # navigation bails out with a recorded NAV FAIL instead of looping forever.
    arrived = [False] * len(robots)
    nav_failed = [False] * len(robots)
    node_tries = [0] * len(robots)
    best_dist = [float("inf")] * len(robots)
    best_tick = [-10 ** 9] * len(robots)
    MAX_NODE_TRIES = 12
    STALL_LIMIT = 25
    agent_id = 0
    tick = 0
    while not all(arrived):
        for ia, robot in enumerate(robots):
            if arrived[ia]:
                continue
            robot_name = robot['name']
            agent_id = int(robot_name[-1]) - 1
            
            # get the pose of robot        
            metadata = c.last_event.events[agent_id].metadata
            location = {
                "x": metadata["agent"]["position"]["x"],
                "y": metadata["agent"]["position"]["y"],
                "z": metadata["agent"]["position"]["z"],
                "rotation": metadata["agent"]["rotation"]["y"],
                "horizon": metadata["agent"]["cameraHorizon"]}
            
            prev_dist_goals[ia] = dist_goals[ia] # store the previous distance to goal
            dist_goals[ia] = distance_pts([location['x'], location['y'], location['z']], crp[ia])
            
            if dist_goals[ia] <= goal_thresh:
                arrived[ia] = True
                print (f"Robot {ia} arrived at goal for {dest_obj} (dist={dist_goals[ia]:.2f})", flush=True)
                continue
            
            # progress = new best distance this window
            if dist_goals[ia] < best_dist[ia] - 0.05:
                best_dist[ia] = dist_goals[ia]
                best_tick[ia] = tick
            
            if tick - best_tick[ia] >= STALL_LIMIT:
                node_tries[ia] += 1
                if node_tries[ia] > MAX_NODE_TRIES:
                    arrived[ia] = True
                    nav_failed[ia] = True
                    nav_failures.append((robot_name, dest_obj))
                    print (f"NAV FAIL: robot {ia} cannot reach {dest_obj} after {MAX_NODE_TRIES} goal nodes", flush=True)
                else:
                    clost_node_location[ia] += 1
                    crp = closest_node(dest_obj_pos, reachable_positions, no_agents, clost_node_location)
                    best_dist[ia] = float("inf")
                    best_tick[ia] = tick
                    print (f"Robot {ia} stalled (dist={dist_goals[ia]:.2f}); switching to goal node #{clost_node_location[ia]} for {dest_obj}", flush=True)
                continue
            
            action_queue.append({'action':'ObjectNavExpertAction', 'position':dict(x=crp[ia][0], y=crp[ia][1], z=crp[ia][2]), 'agent_id':agent_id})
            if tick % 20 == 0:
                print (f"  [nav tick {tick}] robot {ia} -> {dest_obj}: dist={dist_goals[ia]:.2f} best={best_dist[ia]:.2f} node=#{clost_node_location[ia]}", flush=True)
    
        tick += 1
        time.sleep(0.5)
    
    if any(nav_failed):
        print (f"GoToObject({dest_obj}) completed with navigation failures: "
               + ", ".join(r for r, _ in nav_failures), flush=True)

    # align the robot once goal is reached
    # compute angle between robot heading and object
    metadata = c.last_event.events[agent_id].metadata
    robot_location = {
        "x": metadata["agent"]["position"]["x"],
        "y": metadata["agent"]["position"]["y"],
        "z": metadata["agent"]["position"]["z"],
        "rotation": metadata["agent"]["rotation"]["y"],
        "horizon": metadata["agent"]["cameraHorizon"]}
    
    robot_object_vec = [dest_obj_pos[0] -robot_location['x'], dest_obj_pos[2]-robot_location['z']]
    y_axis = [0, 1]
    unit_y = y_axis / np.linalg.norm(y_axis)
    unit_vector = robot_object_vec / np.linalg.norm(robot_object_vec)
    
    angle = math.atan2(np.linalg.det([unit_vector,unit_y]),np.dot(unit_vector,unit_y))
    angle = 360*angle/(2*np.pi)
    angle = (angle + 360) % 360
    rot_angle = angle - robot_location['rotation']
    
    if rot_angle > 0:
        action_queue.append({'action':'RotateRight', 'degrees':abs(rot_angle), 'agent_id':agent_id})
    else:
        action_queue.append({'action':'RotateLeft', 'degrees':abs(rot_angle), 'agent_id':agent_id})
        
    print ("Reached: ", dest_obj)
    if dest_obj == "Cabinet" or dest_obj == "Fridge" or dest_obj == "CounterTop":
        recp_id = dest_obj_id
    
def PickupObject(robots, pick_obj):
    if not isinstance(robots, list):
        # convert robot to a list
        robots = [robots]
    no_agents = len (robots)
    # robots distance to the goal 
    for idx in range(no_agents):
        robot = robots[idx]
        print ("PIcking: ", pick_obj)
        robot_name = robot['name']
        agent_id = int(robot_name[-1]) - 1
        # list of objects in the scene and their centers
        objs = list([obj["objectId"] for obj in c.last_event.metadata["objects"]])
        objs_center = list([obj["axisAlignedBoundingBox"]["center"] for obj in c.last_event.metadata["objects"]])
        pick_obj_id = None
        dest_obj_center = None
        
        for idx, obj in enumerate(objs):
            match = re.match(pick_obj, obj)
            if match is not None:
                pick_obj_id = obj
                dest_obj_center = objs_center[idx]
                if dest_obj_center != {'x': 0.0, 'y': 0.0, 'z': 0.0}:
                    break # find the first instance
        # GoToObject(robot, pick_obj_id)
        # time.sleep(1)
        if pick_obj_id is None:
            print ("GOBJECT NOT FOUND: " + str(pick_obj))
            return
        print ("Picking Up ", pick_obj_id, dest_obj_center)
        action_queue.append({'action':'PickupObject', 'objectId':pick_obj_id, 'agent_id':agent_id})
        time.sleep(1)
    
def PutObject(robot, put_obj, recp):
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    objs_center = list([obj["axisAlignedBoundingBox"]["center"] for obj in c.last_event.metadata["objects"]])
    objs_dists = list([obj["distance"] for obj in c.last_event.metadata["objects"]])

    metadata = c.last_event.events[agent_id].metadata
    robot_location = [metadata["agent"]["position"]["x"], metadata["agent"]["position"]["y"], metadata["agent"]["position"]["z"]]
    dist_to_recp = 9999999 # distance b/w robot and the recp obj
    recp_obj_id = None
    for idx, obj in enumerate(objs):
        match = re.match(recp, obj)
        if match is not None:
            dist = objs_dists[idx]
            if dist < dist_to_recp:
                recp_obj_id = obj
                dest_obj_center = objs_center[idx]
                dist_to_recp = dist
                
    
    global recp_id         
    # if recp_id is not None:
    #     recp_obj_id = recp_id
    # GoToObject(robot, recp_obj_id)
    # time.sleep(1)
    if recp_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(recp))
        return
    action_queue.append({'action':'PutObject', 'objectId':recp_obj_id, 'agent_id':agent_id})
    time.sleep(1)
         
def SwitchOn(robot, sw_obj):
    print ("Switching On: ", sw_obj)
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    
    # turn on all stove burner
    if sw_obj == "StoveKnob":
        for obj in objs:
            match = re.match(sw_obj, obj)
            if match is not None:
                sw_obj_id = obj
                GoToObject(robot, sw_obj_id)
                # time.sleep(1)
                action_queue.append({'action':'ToggleObjectOn', 'objectId':sw_obj_id, 'agent_id':agent_id})
                time.sleep(0.1)
    
    # all objects apart from Stove Burner
    else:
        for mobj in c.last_event.metadata["objects"]:
            # state-aware instance choice: scenes can hold several same-name
            # objects (e.g. two LightSwitches, one already ON); picking an
            # already-on instance makes THOR report "can't toggle object on
            # if it's already on!" and the action is miscounted as failure.
            if re.match(sw_obj, mobj["objectId"]) is not None and not mobj.get("isToggled"):
                sw_obj_id = mobj["objectId"]
                break
        else:
            for obj in objs:
                match = re.match(sw_obj, obj)
                if match is not None:
                    sw_obj_id = obj
                    break # find the first instance
        GoToObject(robot, sw_obj_id)
        time.sleep(1)
        action_queue.append({'action':'ToggleObjectOn', 'objectId':sw_obj_id, 'agent_id':agent_id})
        time.sleep(1)            
        
def SwitchOff(robot, sw_obj):
    print ("Switching Off: ", sw_obj)
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    
    # turn on all stove burner
    if sw_obj == "StoveKnob":
        for obj in objs:
            match = re.match(sw_obj, obj)
            if match is not None:
                sw_obj_id = obj
                action_queue.append({'action':'ToggleObjectOff', 'objectId':sw_obj_id, 'agent_id':agent_id})
                time.sleep(0.1)
    
    # all objects apart from Stove Burner
    else:
        for mobj in c.last_event.metadata["objects"]:
            # state-aware instance choice (see SwitchOn): prefer an instance
            # that is currently toggled on, so switching off can take effect.
            if re.match(sw_obj, mobj["objectId"]) is not None and mobj.get("isToggled"):
                sw_obj_id = mobj["objectId"]
                break
        else:
            for obj in objs:
                match = re.match(sw_obj, obj)
                if match is not None:
                    sw_obj_id = obj
                    break # find the first instance
        GoToObject(robot, sw_obj_id)
        time.sleep(1)
        action_queue.append({'action':'ToggleObjectOff', 'objectId':sw_obj_id, 'agent_id':agent_id})
        time.sleep(1)      
    
def OpenObject(robot, sw_obj):
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    sw_obj_id = None
    
    for obj in objs:
        match = re.match(sw_obj, obj)
        if match is not None:
            sw_obj_id = obj
            break # find the first instance
        
    global recp_id
    if recp_id is not None:
        sw_obj_id = recp_id
    if sw_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(sw_obj))
        return
    
    GoToObject(robot, sw_obj_id)
    time.sleep(1)
    action_queue.append({'action':'OpenObject', 'objectId':sw_obj_id, 'agent_id':agent_id})
    time.sleep(1)
    
def CloseObject(robot, sw_obj):
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    sw_obj_id = None
    
    for obj in objs:
        match = re.match(sw_obj, obj)
        if match is not None:
            sw_obj_id = obj
            break # find the first instance
        
    global recp_id
    if recp_id is not None:
        sw_obj_id = recp_id
    if sw_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(sw_obj))
        return
        
    GoToObject(robot, sw_obj_id)
    time.sleep(1)
    
    action_queue.append({'action':'CloseObject', 'objectId':sw_obj_id, 'agent_id':agent_id}) 
    
    if recp_id is not None:
        recp_id = None
    time.sleep(1)
    
def BreakObject(robot, sw_obj):
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    sw_obj_id = None
    
    for obj in objs:
        match = re.match(sw_obj, obj)
        if match is not None:
            sw_obj_id = obj
            break # find the first instance
    if sw_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(sw_obj))
        return
    GoToObject(robot, sw_obj_id)
    time.sleep(1)
    action_queue.append({'action':'BreakObject', 'objectId':sw_obj_id, 'agent_id':agent_id}) 
    time.sleep(1)
    
def SliceObject(robot, sw_obj):
    print ("Slicing: ", sw_obj)
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    sw_obj_id = None
    
    for obj in objs:
        match = re.match(sw_obj, obj)
        if match is not None:
            sw_obj_id = obj
            break # find the first instance
    if sw_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(sw_obj))
        return
    GoToObject(robot, sw_obj_id)
    time.sleep(1)
    action_queue.append({'action':'SliceObject', 'objectId':sw_obj_id, 'agent_id':agent_id})      
    time.sleep(1)
    
def CleanObject(robot, sw_obj):
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    sw_obj_id = None

    for obj in objs:
        match = re.match(sw_obj, obj)
        if match is not None:
            sw_obj_id = obj
            break # find the first instance
    if sw_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(sw_obj))
        return
    GoToObject(robot, sw_obj_id)
    time.sleep(1)
    action_queue.append({'action':'CleanObject', 'objectId':sw_obj_id, 'agent_id':agent_id}) 
    time.sleep(1)
    
def ThrowObject(robot, sw_obj, recp=None):
    # recp (optional): generated plans may call ThrowObject(robot, obj, dest)
    # meaning "throw obj into/toward dest"; navigate to dest first, then throw.
    robot_name = robot['name']
    agent_id = int(robot_name[-1]) - 1
    objs = list(set([obj["objectId"] for obj in c.last_event.metadata["objects"]]))
    sw_obj_id = None

    for obj in objs:
        match = re.match(sw_obj, obj)
        if match is not None:
            sw_obj_id = obj
            break # find the first instance
    
    if sw_obj_id is None:
        print ("GOBJECT NOT FOUND: " + str(sw_obj))
        return
    if recp is not None:
        GoToObject(robot, recp)
    
    action_queue.append({'action':'ThrowObject', 'objectId':sw_obj_id, 'agent_id':agent_id}) 
    time.sleep(1)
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
no_trans = 0

for i in range(3):
    action_queue.append({'action':'Done'})
    action_queue.append({'action':'Done'})
    action_queue.append({'action':'Done'})
    time.sleep(0.1)

# drain FIRST, stop the consumer LAST: setting task_over before the queue
# empties makes the consumer exit at its next loop check, silently dropping
# any late-enqueued actions (thread-parallel plans enqueue their final skill
# actions right before join() returns, racing the consumer -- diagnosed on
# FP303-T4 where the plan's toggle/open were never processed and Exec was
# vacuously 1.0 with the goal unachieved).
for _wait in range(240):
    if len(action_queue) == 0:
        break
    time.sleep(1)
task_over = True
time.sleep(2)


exec = float(success_exec) / float(total_exec) if total_exec > 0 else 1.0

print (ground_truth)
objs = list([obj for obj in c.last_event.metadata["objects"]])

gcr_tasks = 0.0
gcr_complete = 0.0
for obj_gt in ground_truth:
    obj_name = obj_gt['name']
    state = obj_gt['state']
    contains = obj_gt['contains']
    gcr_tasks += 1
    for obj in objs:
        # if obj_name in obj["name"]:
        #     print (obj)
        if state == 'SLICED':
            if obj_name in obj["name"] and obj["isSliced"]:
                gcr_complete += 1 
                
        if state == 'OFF':
            if obj_name in obj["name"] and not obj["isToggled"]:
                gcr_complete += 1 
        
        if state == 'ON':
            if obj_name in obj["name"] and obj["isToggled"]:
                gcr_complete += 1 
        
        if state == 'HOT':
            # print (obj)
            if obj_name in obj["name"] and obj["temperature"] == 'Hot':
                gcr_complete += 1 
                
        if state == 'COOKED':
            if obj_name in obj["name"] and obj["isCooked"]:
                gcr_complete += 1 
                
        if state == 'OPENED':
            if obj_name in obj["name"] and obj["isOpen"]:
                gcr_complete += 1 
                
        if state == 'CLOSED':
            if obj_name in obj["name"] and not obj["isOpen"]:
                gcr_complete += 1 
                
        if state == 'PICKED':
            if obj_name in obj["name"] and obj["isPickedUp"]:
                gcr_complete += 1 
        
        if len(contains) != 0 and obj_name in obj["name"]:
            print (contains, obj_name, obj["name"])   
            for rec in contains:
                if obj['receptacleObjectIds'] is not None:
                    for r in obj['receptacleObjectIds']:
                        print (rec, r)
                        if rec in r:
                            print (rec, r)
                            gcr_complete += 1 
                    
            
             
sr = 0
tc = 0
if gcr_tasks == 0:
    gcr = 1
else:
    gcr = gcr_complete / gcr_tasks

if gcr == 1.0:
    tc = 1 
    
max_trans += 1
no_trans_gt += 1
print (no_trans_gt, max_trans, no_trans)
if max_trans == no_trans_gt and no_trans_gt == no_trans:
    ru = 1
elif max_trans == no_trans_gt:
    ru = 0
else:
    ru =  (max_trans - no_trans) / (max_trans - no_trans_gt)

if tc == 1 and ru == 1:
    sr = 1

print (f"SR:{sr}, TC:{tc}, GCR:{gcr}, Exec:{exec}, RU:{ru}")

# navigation failure report (physical execution diagnostics)
try:
    if nav_failures:
        print (f"NAV_FAILURES:{len(nav_failures)} " + "; ".join(
            f"{r}->{o}" for r, o in nav_failures))
    else:
        print ("NAV_FAILURES:0")
except NameError:
    pass

try:
    generate_video()
except Exception as _gv:
    print ("video generation skipped:", _gv)