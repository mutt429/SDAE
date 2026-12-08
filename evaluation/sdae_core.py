"""SDAE core engine: plan parsing, symbolic execution, contract checking, metrics.

Components
----------
1. PlanParser      - parse decomposed_plan.py / code_plan.py (AST level) into
                     subtasks, action chains, robot assignments and parallel groups.
2. SymbolicExec    - deterministic first-order state machine that replays a parsed
                     plan and computes the five SMART-LLM metrics (SR/TC/GCR/RU/Exe)
                     against the dataset goal states.
3. ContractChecker - stage-wise hard-invariant checks (DEC-* / ALLOC-*).
4. Oracle          - programmatic oracles: golden decomposition code and
                     optimal-allocation code generated from golden labels.

Design note: the symbolic executor is an *idealized* executor. It is used (a) as
the EXEC oracle in Shapley counterfactuals and (b) as a fast proxy for the real
AI2-THOR executor; fidelity against AI2-THOR is measured separately on a subset.
"""
import ast
import json
import re
from itertools import combinations
from pathlib import Path

SKILL_SET = {
    "GoToObject", "OpenObject", "CloseObject", "BreakObject", "SliceObject",
    "SwitchOn", "SwitchOff", "CleanObject", "PickupObject", "PutObject",
    "DropHandObject", "ThrowObject", "PushObject", "PullObject",
}

# ---------------------------------------------------------------- plan parsing


class PlanParser:
    """Parse SMART-LLM style pythonic plans.

    Handles both decomposition output (functions without robots) and
    allocation output (functions taking robot_list, called with robots[i],
    optionally parallelized via threading.Thread).
    """

    def __init__(self, code_text, robots):
        """robots: list of robot dicts [{'name': 'robot1', 'skills': [...],
        'mass'/'mass_capacity': x}, ...] in task order."""
        self.code = code_text
        self.robots = robots
        self.parse_error = None
        self.subtasks = []          # [{'fn': name, 'actions': [(skill, robot_idx, args)], 'robots': set}]
        self.serial_groups = []     # list of lists of subtask indices (execution structure)
        self.calls = []             # raw module-level calls
        self._parse()

    # -- public helpers ------------------------------------------------
    @property
    def ok(self):
        return self.parse_error is None

    def robot_capacity(self, idx):
        r = self.robots[idx]
        return r.get("mass_capacity", r.get("mass", 1e9))

    def robot_skills(self, idx):
        return set(self.robots[idx]["skills"])

    # -- parsing -------------------------------------------------------
    def _parse(self):
        try:
            tree = ast.parse(self.code)
        except SyntaxError as e:
            self.parse_error = f"SyntaxError: {e}"
            return

        fndefs = {}     # name -> (args, [action tuples])
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                fndefs[node.name] = self._parse_fn(node)

        # module-level statements in order -> build execution structure
        groups = []         # each: {'threads': [fn names], 'seq': [fn names]}
        current_threads = []
        seq_calls = []

        for node in tree.body:
            if isinstance(node, ast.Assign):
                # t1 = threading.Thread(target=fn, args=([robots[0]],))
                info = self._parse_thread_assign(node)
                if info is not None:
                    current_threads.append(info)
            elif isinstance(node, ast.Expr):
                call = node.value
                if not isinstance(call, ast.Call):
                    continue
                fname = self._callee(call)
                if fname == "start" and current_threads:
                    # starting accumulated threads: consume assigns up to match
                    continue
                if fname == "join":
                    if current_threads:
                        groups.append(("parallel", current_threads))
                        current_threads = []
                    continue
                if fname in fndefs:
                    robot_args = self._parse_fn_call_robots(call)
                    groups.append(("serial", [(fname, robot_args)]))
                else:
                    # unknown module-level call (e.g. fn([robots[0]]) style)
                    if fname in fndefs:
                        continue
                    self.calls.append(fname)
            # ignore everything else

        if current_threads:
            groups.append(("parallel", current_threads))

        # flatten into subtask list + serial groups
        order = 0
        for kind, items in groups:
            idxs = []
            for fname, robot_idxs in items:
                team = [r for r in robot_idxs if r is not None]
                actions = self._resolve_action_robots(fndefs[fname]["actions"], team)
                self.subtasks.append({
                    "fn": fname, "order": order,
                    "actions": actions,
                    "robots": set(team),
                    "parallel": (kind == "parallel" and len(items) > 1),
                })
                idxs.append(len(self.subtasks) - 1)
                order += 1
            if idxs:
                self.serial_groups.append(idxs)

    @staticmethod
    def _resolve_action_robots(raw_actions, team):
        """Map ('local'|'global', i) robot refs to concrete global indices.
        A missing/empty team (decomposition stage) keeps robot = None."""
        out = []
        for skill, ref, args in raw_actions:
            if ref is None or not team:
                out.append((skill, None, args))
            elif ref[0] == "local":
                out.append((skill, team[ref[1]] if ref[1] < len(team) else None, args))
            else:
                out.append((skill, ref[1], args))
        return out

    def _parse_fn(self, node):
        """Extract action calls inside a function body; robot argument may be
        robot_list[0], robots[0], or absent (decomposition stage)."""
        actions = []
        for stmt in ast.walk(node):
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
                call = stmt.value
                actions.extend(self._parse_action_call(call))
        return {"actions": actions}

    def _parse_action_call(self, call):
        fname = self._callee(call)
        if fname not in SKILL_SET:
            return []
        args = [a.value for a in call.args if isinstance(a, ast.Constant)
                and isinstance(a.value, str)]
        robot_ref = None
        for a in call.args:
            ref = self._robot_ref(a)
            if ref is not None:
                robot_ref = ref
                break
        return [(fname, robot_ref, args)]

    def _robot_ref(self, node):
        """Match `robot_list[0]` (team-local) / `robots[0]` (global) refs.
        Returns ('local', i) or ('global', i), else None."""
        def base_ref(n):
            if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name):
                base = n.value.id
                s = n.slice
                if base == "robot_list" and isinstance(s, ast.Constant) and isinstance(s.value, int):
                    return ("local", s.value)
                if base in ("robots", "robotList") and isinstance(s, ast.Constant) and isinstance(s.value, int):
                    return ("global", s.value)
            return None

        r = base_ref(node)
        if r is not None:
            return r
        # bare name argument: a function parameter (e.g. `GoToObject(robot, 'Knife')`)
        # or the whole team passed as a list (`PickupObject(robot_list, 'Vase')`
        # meaning both robots lift together) -> the first member of the
        # call-site team
        if isinstance(node, ast.Name):
            return ("local", 0)
        # nested: robots[0][0] / robot_list[0][0] -> use the inner index
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Subscript):
            inner = base_ref(node.value)
            if inner is not None:
                s = node.slice
                if isinstance(s, ast.Constant) and isinstance(s.value, int):
                    return (inner[0], s.value)
        return None

    def _robot_index(self, node):
        r = self._robot_ref(node)
        return r[1] if r else None

    def _parse_thread_assign(self, node):
        """t1 = threading.Thread(target=fn, args=([robots[0]],)) -> (fn, [0])"""
        if not (len(node.targets) == 1 and isinstance(node.value, ast.Call)):
            return None
        call = node.value
        if self._callee(call) != "Thread":
            return None
        fname, robot_idxs = None, []
        for kw in call.keywords:
            if kw.arg == "target" and isinstance(kw.value, ast.Name):
                fname = kw.value.id
            if kw.arg == "args" and isinstance(kw.value, ast.Tuple if hasattr(ast, "Tuple") else ast.List) or \
               (kw.arg == "args" and isinstance(kw.value, (ast.List, ast.Tuple))):
                for el in kw.value.elts:
                    if isinstance(el, (ast.List, ast.Tuple)):
                        for e2 in el.elts:
                            idx = self._robot_index(e2)
                            if idx is not None:
                                robot_idxs.append(idx)
                    else:
                        idx = self._robot_index(el)
                        if idx is not None:
                            robot_idxs.append(idx)
        if fname is None:
            return None
        if not robot_idxs:
            robot_idxs = [None]
        return (fname, robot_idxs)

    def _parse_fn_call_robots(self, call):
        """fn([robots[0]]) or fn(robots[0]) or fn() -> robot indices used."""
        idxs = []
        for a in call.args:
            if isinstance(a, (ast.List, ast.Tuple)):
                for e2 in a.elts:
                    i = self._robot_index(e2)
                    if i is not None:
                        idxs.append(i)
            else:
                i = self._robot_index(a)
                if i is not None:
                    idxs.append(i)
        return idxs

    @staticmethod
    def _callee(call):
        f = call.func
        if isinstance(f, ast.Name):
            return f.id
        if isinstance(f, ast.Attribute):
            return f.attr
        return None


# ------------------------------------------------------------ symbolic exec


class SymbolicExec:
    """Deterministic state machine over AI2-THOR-like object semantics."""

    def __init__(self, objects, goal_states, no_trans_gt, max_trans):
        """objects: [{'name':..., 'mass':...}], goal_states: dataset object_states."""
        self.mass = {o["name"]: o["mass"] for o in objects}
        self.goal = goal_states
        self.no_trans_gt = no_trans_gt + 1
        self.max_trans = max_trans + 1
        self.reset()

    def reset(self):
        self.held = {}            # robot_idx -> obj
        self.contains = {}        # receptacle -> set(obj)
        self.sliced = set()
        self.toggled = {}         # obj -> bool
        self.cooked = set()
        self.opened = {}
        self.broken = set()
        self.total = 0
        self.success = 0
        self.no_trans = None

    # -- goal-name normalization ---------------------------------------
    @staticmethod
    def norm(name):
        """Normalize dirty dataset names: strip spaces/commas, lowercase,
        map known aliases ('trash' -> garbage can)."""
        n = name.strip().strip(',').strip().lower()
        alias = {'trash': 'garbagecan', 'garbagecan ': 'garbagecan'}
        return alias.get(n, n)

    @staticmethod
    def _match(query, target):
        """Case-insensitive containment/prefix match between normalized names."""
        q, t = SymbolicExec.norm(query), SymbolicExec.norm(target)
        return q == t or q.startswith(t) or t.startswith(q)

    # -- one action ----------------------------------------------------
    def step(self, skill, robot_idx, args):
        """Execute one action; returns True on success."""
        self.total += 1
        ok = self._apply(skill, robot_idx, args)
        if ok:
            self.success += 1
        return ok

    def _apply(self, skill, robot, args):
        if skill == "GoToObject":
            return len(args) >= 1 and self._obj_exists(args[0])
        if skill == "PickupObject":
            if not args or robot is None or robot in self.held:
                return False
            o = args[0]
            if not self._obj_exists(o):
                return False
            self.held[robot] = o
            return True
        if skill == "PutObject":
            if len(args) < 2 or robot is None or self.held.get(robot) != args[0]:
                return False
            if not self._obj_exists(args[1]):
                return False
            self.contains.setdefault(args[1], set()).add(args[0])
            del self.held[robot]
            return True
        if skill == "DropHandObject":
            if robot is None or robot not in self.held:
                return False
            del self.held[robot]
            return True
        if skill == "ThrowObject":
            if not args or robot is None or self.held.get(robot) != args[0]:
                return False
            # approximation: thrown held object lands in the nearest garbage can
            self.contains.setdefault("GarbageCan", set()).add(args[0])
            del self.held[robot]
            return True
        if skill == "SliceObject":
            if not args or not self._obj_exists(args[0]):
                return False
            self.sliced.add(args[0])
            return True
        if skill in ("SwitchOn", "SwitchOff"):
            if not args or not self._obj_exists(args[0]):
                return False
            self.toggled[args[0]] = (skill == "SwitchOn")
            if skill == "SwitchOn" and args[0] in ("Microwave", "Toaster", "StoveBurner", "CoffeeMachine"):
                for o in self.contains.get(args[0], set()):
                    self.cooked.add(o)
            return True
        if skill == "OpenObject":
            if not args or not self._obj_exists(args[0]):
                return False
            self.opened[args[0]] = True
            return True
        if skill == "CloseObject":
            if not args or not self._obj_exists(args[0]):
                return False
            self.opened[args[0]] = False
            return True
        if skill == "BreakObject":
            if not args or not self._obj_exists(args[0]):
                return False
            self.broken.add(args[0])
            return True
        if skill in ("CleanObject", "PushObject", "PullObject"):
            return bool(args) and self._obj_exists(args[0])
        return False

    def _obj_exists(self, name):
        if name in self.mass:
            return True
        # sliced objects spawn new names (Bread -> BreadSlice_1..); allow prefix match
        for o in self.mass:
            if name.startswith(o):
                return True
        # spawned slices: any known object is a prefix of name (BreadSlice of Bread)
        for base in list(self.sliced):
            if name.startswith(base):
                return True
        return False

    # -- run a whole parsed plan ----------------------------------------
    def run(self, parser: PlanParser, n_serial_groups_override=None):
        self.reset()
        for group in parser.serial_groups:
            for st_idx in group:
                st = parser.subtasks[st_idx]
                for skill, robot, args in st["actions"]:
                    self.step(skill, robot, args)
        # SMART-LLM semantics: no_trans counts serial execution *groups*
        # (module-level call segments), matching execute_plan.append_trans_ctr.
        n_groups = len(parser.serial_groups)
        self.no_trans = n_groups if n_groups > 0 else len(parser.subtasks)
        if n_serial_groups_override is not None:
            self.no_trans = n_serial_groups_override
        return self.metrics()

    # -- metrics ---------------------------------------------------------
    def gcr(self):
        done, total = 0, 0
        for g in self.goal:
            name, state, contains = g["name"], g.get("state"), g.get("contains") or []
            if state not in (None, "None", ""):
                total += 1
                if state == "SLICED":
                    done += int(any(self._match(name, s) for s in self.sliced))
                elif state == "BROKEN":
                    done += int(any(self._match(name, b) for b in self.broken))
                elif state == "ON":
                    done += int(any(self._match(name, t) and v
                                    for t, v in self.toggled.items()))
                elif state == "OFF":
                    done += int(any(self._match(name, t) and not v
                                    for t, v in self.toggled.items()) or
                                not any(self._match(name, t) for t in self.toggled))
                elif state in ("HOT", "COOKED"):
                    done += int(any(self._match(name, c) for c in self.cooked))
                elif state == "OPENED":
                    done += int(any(self._match(name, o) and v
                                    for o, v in self.opened.items()))
                elif state == "CLOSED":
                    done += int(any(self._match(name, o) and not v
                                    for o, v in self.opened.items()) or
                                not any(self._match(name, o) for o in self.opened))
                elif state == "PICKED":
                    done += int(any(self._match(name, o) for o in self.held.values()))
            if contains:
                for rec in contains:
                    total += 1
                    done += int(any(self._match(rec, o)
                                    for objs in self.contains.values() for o in objs) or
                               any(self._match(rec, o)
                                   for o in self.contains.get(name, set())))
        return done / total if total else 1.0

    def metrics(self):
        gcr = self.gcr()
        tc = 1 if gcr == 1.0 else 0
        exe = self.success / self.total if self.total else 0.0
        # RU per SMART-LLM: 1 if experiment transitions == gt transitions;
        # 0 if gt == max; else interpolate
        # Bugfix (SDAE revision): the original degenerate branch scored
        # over-parallel plans (no < gt) as 0 when max == gt, while the same
        # plans score 1 (via clamp) whenever max > gt -- the same behaviour
        # judged two ways. Unified: no <= gt counts as full parallelism.
        if self.no_trans is not None and self.no_trans <= self.no_trans_gt:
            ru = 1.0
        elif self.max_trans == self.no_trans_gt == self.no_trans:
            ru = 1.0
        elif self.max_trans == self.no_trans_gt:
            ru = 0.0
        else:
            ru = (self.max_trans - self.no_trans) / (self.max_trans - self.no_trans_gt)
            ru = max(0.0, min(1.0, ru))
        sr = 1 if (tc == 1 and ru == 1) else 0
        return {"SR": sr, "TC": tc, "GCR": round(gcr, 3), "RU": round(ru, 3),
                "Exe": round(exe, 3),
                "E2E": round((gcr + ru + exe) / 3, 3)}


# --------------------------------------------------------- contract checks


class ContractChecker:
    """Stage-wise hard invariants. All checks are decidable from the problem
    definition alone (skills, robots, object table) - no golden labels needed,
    except DEC-COVER which uses dataset goal states."""

    def __init__(self, objects, robots):
        self.objnames = {o["name"] for o in objects}
        self.robots = robots

    def check_dec(self, parser: PlanParser, goal_states):
        res = {}
        res["DEC-PARSE"] = parser.ok
        if not parser.ok:
            return res, [parser.parse_error]
        violations = []
        skills_ok, objs_ok = True, True
        for st in parser.subtasks:
            for skill, robot, args in st["actions"]:
                if skill not in SKILL_SET:
                    skills_ok = False
                    violations.append(f"unknown skill {skill}")
                for a in args:
                    if a not in self.objnames and not any(
                            a.startswith(o) or o.startswith(a) for o in self.objnames):
                        objs_ok = False
                        violations.append(f"object {a} not in environment")
        res["DEC-SKILL"] = skills_ok
        res["DEC-OBJ"] = objs_ok
        # DEC-COVER: every object mentioned by the goal must be manipulated
        goal_objs = set()
        for g in goal_states:
            goal_objs.add(g["name"])
            goal_objs.update(g.get("contains") or [])
        manipulated = {a for st in parser.subtasks for (_, _, args) in [st["actions"][0]] for a in args}
        for st in parser.subtasks:
            for skill, robot, args in st["actions"]:
                manipulated.update(args)
        # sliced spawns (Bread -> BreadSlice) and container goals: prefix match
        covered = all(
            any(g.startswith(m) or m.startswith(g) or g == m for m in manipulated)
            for g in goal_objs)
        res["DEC-COVER"] = covered
        if not covered:
            missing = {g for g in goal_objs if not any(
                g.startswith(m) or m.startswith(g) for m in manipulated)}
            violations.append("goal objects not covered: {"
                              + ", ".join(sorted(missing)) + "}")
        return res, violations

    def check_alloc(self, parser: PlanParser, obj_mass=None):
        res, violations = {}, []
        res["ALLOC-PARSE"] = parser.ok
        if not parser.ok:
            return res, [parser.parse_error]
        skill_ok, mass_ok, conf_ok = True, True, True
        for st in parser.subtasks:
            used_skills = {s for s, _, _ in st["actions"] if s != "GoToObject"}
            if not st["robots"] or all(r is None for r in st["robots"]):
                violations.append(f"subtask {st['fn']}: no robot assigned")
                skill_ok = False
                continue
            for r in st["robots"]:
                if r is None or r >= len(self.robots):
                    continue
                # ALLOC-SKILL: each robot must individually cover the skills it executes
                robot_used = {s for s, ri, _ in st["actions"] if ri == r and s != "GoToObject"}
                missing = robot_used - set(self.robots[r]["skills"])
                if missing:
                    skill_ok = False
                    violations.append(
                        f"subtask {st['fn']}: robot{r + 1} lacks skills "
                        + ", ".join(sorted(missing)))
                # ALLOC-MASS: objects this robot picks up must fit its capacity
                cap = self.robots[r].get("mass_capacity",
                                        self.robots[r].get("mass", 1e9))
                for s, ri, args in st["actions"]:
                    if ri == r and s in ("PickupObject",) and args:
                        m = (obj_mass or {}).get(args[0])
                        if m is not None and m > cap:
                            mass_ok = False
                            violations.append(
                                f"subtask {st['fn']}: robot{r + 1} capacity {cap} < mass {m} of {args[0]}")
        # ALLOC-NOCONF: same robot in the same parallel group twice
        for group in parser.serial_groups:
            seen = []
            for idx in group:
                seen.extend(parser.subtasks[idx]["robots"])
            dups = {r for r in seen if r is not None and seen.count(r) > 1}
            if dups:
                conf_ok = False
                violations.append("parallel group reuses robots "
                                  + ", ".join(sorted(dups)))
        # ALLOC-HOLD: physical holding-chain consistency - the robot that
        # picks an object up must be the one that puts / throws / drops it
        # (no handover primitive exists in the skill set).
        hold_ok = True
        holder = {}          # object -> robot that holds it
        for group in parser.serial_groups:
            for idx in group:
                for skill, robot, args in parser.subtasks[idx]["actions"]:
                    if robot is None or not args:
                        continue
                    if skill == "PickupObject":
                        holder[args[0]] = robot
                    elif skill in ("PutObject", "ThrowObject", "DropHandObject"):
                        obj = args[0] if skill != "DropHandObject" else \
                            next((o for o, r in holder.items() if r == robot), None)
                        if obj is not None and holder.get(obj) not in (None, robot):
                            hold_ok = False
                            violations.append(
                                f"holding-chain violation: robot{robot + 1} "
                                f"{skill} {obj} held by robot{holder[obj] + 1}")
                        if obj is not None:
                            del holder[obj]
        res["ALLOC-SKILL"] = skill_ok
        res["ALLOC-MASS"] = mass_ok
        res["ALLOC-NOCONF"] = conf_ok
        res["ALLOC-HOLD"] = hold_ok
        return res, violations


# ------------------------------------------------------------------- oracle


class Oracle:
    """Programmatic oracles from golden labels."""

    def __init__(self, labels, robots):
        """labels: golden label dict of one task; robots: robot dicts in task order."""
        self.L = labels
        self.robots = robots

    def _robot_for(self, needed_skills, used_mass=0.0, exclude=None):
        """Smallest-index robot covering all needed skills and mass, not in
        `exclude` (robots already busy in the same parallel group)."""
        exclude = exclude or set()
        best = None
        for i, r in enumerate(self.robots):
            if i in exclude:
                continue
            if needed_skills <= set(r["skills"]):
                cap = r.get("mass_capacity", r.get("mass", 1e9))
                if cap >= used_mass:
                    best = i
                    break
        return best

    def dec_code(self):
        """Golden decomposition plan in SMART-LLM format."""
        lines = ["# GENERAL TASK DECOMPOSITION",
                 "# Independent subtasks:"]
        for st in self.L["subtasks"]:
            lines.append(f"# SubTask {st['id'][1:]}: {st['id']} ({', '.join(st['skills'])})")
        lines.append("# CODE")
        for st in self.L["subtasks"]:
            fn = st["id"]
            lines.append(f"def {fn}():")
            for j, (skill, *args) in enumerate(st["actions"]):
                argstr = ", ".join(f"'{a}'" for a in args)
                lines.append(f"    {skill}({argstr})")
            lines.append("")
        return "\n".join(lines)

    def alloc_code(self):
        """Optimal allocation: per subtask pick the smallest-index robot that
        covers its skills and mass; robots are never reused within the same
        parallel (dependency-level) group; group subtasks by dependency levels."""
        # dependency levels -> serial groups
        ids = [st["id"] for st in self.L["subtasks"]]
        deps = {st["id"]: st["depends_on"] for st in self.L["subtasks"]}
        levels = {}
        def level(sid):
            if sid in levels:
                return levels[sid]
            levels[sid] = 0 if not deps[sid] else 1 + max(level(d) for d in deps[sid])
            return levels[sid]
        for sid in ids:
            level(sid)
        maxlv = max(levels.values()) if levels else 0
        groups = [[] for _ in range(maxlv + 1)]
        for sid in ids:
            groups[levels[sid]].append(sid)

        # assign robots; avoid reuse within a group; prefer robots not
        # already used by an earlier serial group (global robot diversity)
        # when an equally capable robot exists -- keeps one robot from
        # serially monopolising every subtask (FP201-T3 physical failure)
        assign = {}
        used_ever = set()
        for g in groups:
            used = set()
            for sid in g:
                st = next(s for s in self.L["subtasks"] if s["id"] == sid)
                need = set(st["skills"])
                r = self._robot_for(need, exclude=used | used_ever)
                if r is None:
                    r = self._robot_for(need, exclude=used)
                if r is None:
                    # team needed: minimal set covering skills (first-fit)
                    team, covered = [], set()
                    for i, rb in enumerate(self.robots):
                        covered |= set(rb["skills"])
                        team.append(i)
                        if need <= covered:
                            break
                    assign[sid] = team
                    used.update(team)
                else:
                    assign[sid] = [r]
                    used.add(r)
            used_ever |= used

        # emit code
        out = []
        for st in self.L["subtasks"]:
            fn = st["id"]
            robots = assign[st["id"]]
            out.append(f"def {fn}(robot_list):")
            rvar = "robot_list[0]" if len(robots) == 1 else "robot_list"
            for (skill, *args) in st["actions"]:
                argstr = ", ".join(f"'{a}'" for a in args)
                out.append(f"    {skill}({rvar}, {argstr})" if len(robots) == 1
                           else f"    {skill}(robot_list[0], {argstr})")
            out.append("")
        for lv, g in enumerate(groups):
            if len(g) == 1:
                sid = g[0]
                robots = assign[sid]
                out.append(f"{sid}([{', '.join(f'robots[{i}]' for i in robots)}])")
            else:
                threads = []
                for k, sid in enumerate(g):
                    robots = assign[sid]
                    out.append(f"t{lv}_{k} = threading.Thread(target={sid}, args=([{', '.join(f'robots[{i}]' for i in robots)}],))")
                    threads.append(f"t{lv}_{k}")
                for t in threads:
                    out.append(f"{t}.start()")
                for t in threads:
                    out.append(f"{t}.join()")
        return "\n".join(out), assign, len(groups)


# ----------------------------------------------------------------- shapley


def shapley_values(players, v):
    """Exact Shapley values for a scalar characteristic function v over subsets.
    players: list of stage ids; v: dict subset-tuple -> score (must contain all subsets)."""
    from math import factorial
    n = len(players)
    phi = {p: 0.0 for p in players}
    for p in players:
        others = [q for q in players if q != p]
        for r in range(len(others) + 1):
            for S in combinations(others, r):
                w_p = v[tuple(sorted(S + (p,)))]
                w_s = v[tuple(sorted(S))]
                weight = factorial(r) * factorial(n - r - 1) / factorial(n)
                phi[p] += weight * (w_p - w_s)
    return {k: round(val, 4) for k, val in phi.items()}


def load_task_env(log_dir):
    """Read robots / floor / goal / trans / objects from a SMART-LLM log dir."""
    txt = Path(log_dir, "log.txt").read_text()
    lines = txt.splitlines()
    robots = None
    for ln in lines:
        if ln.startswith("robots = "):
            robots = eval(ln[len("robots = "):])  # noqa: S307 - trusted local log
            break
    objects = None
    for ln in lines:
        if ln.startswith("objects = "):
            objects = eval(ln[len("objects = "):])
            break
    floor = None
    for ln in lines:
        if ln.startswith("Floor Plan: "):
            floor = int(ln.split(": ")[1])
            break
    return {"robots": robots, "objects": objects, "floor": floor, "lines": lines}
