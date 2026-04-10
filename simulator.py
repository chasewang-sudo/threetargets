#!/usr/bin/env python3
import argparse
import csv
import json
import math
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


GRID_SIZE = 8
TIME_LIMIT = 180.0
GAME_MODE_MOLE = "mole"
GAME_MODE_SCORE = "score"
GAME_MODES = {GAME_MODE_MOLE, GAME_MODE_SCORE}
MOLE_REWARD_RATE = 0.1
MOLE_MODE_CONFIG_FIXED = "config_fixed"
MOLE_MODE_CONFIG_FIXED_UNIFORM30 = "config_fixed_uniform30"
MOLE_MODES = {
    MOLE_MODE_CONFIG_FIXED,
    MOLE_MODE_CONFIG_FIXED_UNIFORM30,
}
DEFAULT_MOLE_MODE = MOLE_MODE_CONFIG_FIXED
DEFAULT_GAME_MODE = GAME_MODE_SCORE
FIXED_RETURN_MULTIPLIER = 2.0
DEFAULT_POLICY = "survival_mobility"
POLICY_META = {
    "survival_mobility": {"version": "V2", "name_zh": "生存机动"},
    "lookahead_2ply": {"version": "V3", "name_zh": "双步前瞻"},
    "triplet_beam": {"version": "V4", "name_zh": "三块束搜索"},
    "score_human": {"version": "H1", "name_zh": "普通人"},
    "score_casual": {"version": "H2", "name_zh": "随缘玩家"},
    "score_chain": {"version": "S1", "name_zh": "分数连消"},
    "score_chain_v2": {"version": "S2", "name_zh": "分数续链"},
    "score_chain_v3": {"version": "S3", "name_zh": "分数组束"},
}
SCORE_POLICIES = {"score_human", "score_casual", "score_chain", "score_chain_v2", "score_chain_v3"}
DEFAULT_SCORE_POLICY = "score_chain_v3"
POLICY_ALIASES = {
    "survival_mobility": "survival_mobility",
    "improved": "survival_mobility",
    "lookahead_2ply": "lookahead_2ply",
    "latest": "lookahead_2ply",
    "triplet_beam": "triplet_beam",
    "score_human": "score_human",
    "score_casual": "score_casual",
    "score_chain": "score_chain",
    "score_chain_v2": "score_chain_v2",
    "score_chain_v3": "score_chain_v3",
    "human": "score_human",
    "casual_human": "score_casual",
    "messy": "score_casual",
    "randomish": "score_casual",
    "casual": "score_human",
    "normal_score": "score_human",
    "score": "score_chain_v3",
    "score_mode": "score_chain_v3",
    "chain_score": "score_chain_v3",
    "score2": "score_chain_v2",
    "score3": "score_chain_v3",
    "chain_score_v2": "score_chain_v2",
    "chain_score_v3": "score_chain_v3",
    "beam_triplet": "triplet_beam",
    "生存机动": "survival_mobility",
    "双步前瞻": "lookahead_2ply",
    "三块束搜索": "triplet_beam",
    "普通人": "score_human",
    "随缘玩家": "score_casual",
    "瞎放玩家": "score_casual",
    "分数连消": "score_chain",
    "分数续链": "score_chain_v2",
    "分数组束": "score_chain_v3",
    "h1": "score_human",
    "h2": "score_casual",
    "v2": "survival_mobility",
    "v3": "lookahead_2ply",
    "v4": "triplet_beam",
    "s1": "score_chain",
    "s2": "score_chain_v2",
    "s3": "score_chain_v3",
}

ROOT_DIR = Path(__file__).resolve().parent
SEED_MOLE_CONFIG_FILE = ROOT_DIR / "seed_moles_config.jsonl"
SEED_MOLE_CONFIG_FILE_UNIFORM30 = ROOT_DIR / "seed_moles.jsonl"
MOLE_FIGURE_FILE = ROOT_DIR / "mole_figure_config.json"
_SEED_MOLE_CONFIG = None
_SEED_MOLE_CONFIG_UNIFORM30 = None
_MOLE_POSITION_CONFIG = None
_SEED_MOLE_PLAN_CACHE: Dict[Tuple, dict] = {}
_SEED_CASES_CACHE: Dict[Tuple[str, int], List[dict]] = {}


BLOCK_FIGURES = [
    {"id": "1111001", "s": [[1]]},
    {"id": "1122003", "s": [[1, 1]]},
    {"id": "1212003", "s": [[1], [1]]},
    {"id": "1222009", "s": [[1, 0], [0, 1]]},
    {"id": "1222006", "s": [[0, 1], [1, 0]]},
    {"id": "1133007", "s": [[1, 1, 1]]},
    {"id": "1313007", "s": [[1], [1], [1]]},
    {"id": "1223007", "s": [[0, 1], [1, 1]]},
    {"id": "1223013", "s": [[1, 1], [0, 1]]},
    {"id": "1223014", "s": [[1, 1], [1, 0]]},
    {"id": "1223011", "s": [[1, 0], [1, 1]]},
    {"id": "1224015", "s": [[1, 1], [1, 1]]},
    {"id": "1234058", "s": [[1, 1, 1], [0, 1, 0]]},
    {"id": "1324046", "s": [[1, 0], [1, 1], [1, 0]]},
    {"id": "1234023", "s": [[0, 1, 0], [1, 1, 1]]},
    {"id": "1324029", "s": [[0, 1], [1, 1], [0, 1]]},
    {"id": "1234015", "s": [[0, 0, 1], [1, 1, 1]]},
    {"id": "1324053", "s": [[1, 1], [0, 1], [0, 1]]},
    {"id": "1234060", "s": [[1, 1, 1], [1, 0, 0]]},
    {"id": "1324043", "s": [[1, 0], [1, 0], [1, 1]]},
    {"id": "1234039", "s": [[1, 0, 0], [1, 1, 1]]},
    {"id": "1324023", "s": [[0, 1], [0, 1], [1, 1]]},
    {"id": "1234057", "s": [[1, 1, 1], [0, 0, 1]]},
    {"id": "1324058", "s": [[1, 1], [1, 0], [1, 0]]},
    {"id": "1234030", "s": [[0, 1, 1], [1, 1, 0]]},
    {"id": "1234051", "s": [[1, 1, 0], [0, 1, 1]]},
    {"id": "1324045", "s": [[1, 0], [1, 1], [0, 1]]},
    {"id": "1324030", "s": [[0, 1], [1, 1], [1, 0]]},
    {"id": "1333273", "s": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
    {"id": "1333084", "s": [[0, 0, 1], [0, 1, 0], [1, 0, 0]]},
    {"id": "1144015", "s": [[1, 1, 1, 1]]},
    {"id": "1414015", "s": [[1], [1], [1], [1]]},
    {"id": "1326063", "s": [[1, 1], [1, 1], [1, 1]]},
    {"id": "1236063", "s": [[1, 1, 1], [1, 1, 1]]},
    {"id": "1155031", "s": [[1, 1, 1, 1, 1]]},
    {"id": "1515031", "s": [[1], [1], [1], [1], [1]]},
    {"id": "1335079", "s": [[0, 0, 1], [0, 0, 1], [1, 1, 1]]},
    {"id": "1335457", "s": [[1, 1, 1], [0, 0, 1], [0, 0, 1]]},
    {"id": "1335484", "s": [[1, 1, 1], [1, 0, 0], [1, 0, 0]]},
    {"id": "1335295", "s": [[1, 0, 0], [1, 0, 0], [1, 1, 1]]},
    {"id": "1339511", "s": [[1, 1, 1], [1, 1, 1], [1, 1, 1]]},
]
SHAPE_BY_ID = {x["id"]: x["s"] for x in BLOCK_FIGURES}


@dataclass
class Mole:
    r: int
    c: int
    block_id: int
    freeze_turns: int = 1


@dataclass
class Piece:
    shape_id: str
    shape: List[List[int]]
    seq_index: int
    has_mole: bool
    mole_pos: Optional[Tuple[int, int]]


def parse_difficulty(seed_name: str) -> str:
    m = re.search(r"_(D(E|\d+)|R\d+)_", seed_name, re.I)
    if not m:
        return "Unknown"
    token = m.group(1).upper()
    return "Easy" if token == "DE" else token


def difficulty_rank(diff: str) -> int:
    token = (diff or "").strip().upper()
    if token == "EASY":
        return 0
    if token.startswith("D"):
        try:
            return int(token[1:])
        except Exception:
            return -1
    if token.startswith("R"):
        try:
            return 100 + int(token[1:])
        except Exception:
            return 100
    return -1


def normalize_policy(policy: str) -> str:
    key = (policy or "").strip().lower()
    return POLICY_ALIASES.get(key, DEFAULT_POLICY)


def policy_for_game_mode(policy: str, game_mode: str) -> str:
    mode = resolve_game_mode(game_mode)
    normalized = normalize_policy(policy)
    if mode == GAME_MODE_SCORE:
        return normalized if normalized in SCORE_POLICIES else DEFAULT_SCORE_POLICY
    if normalized in SCORE_POLICIES:
        return DEFAULT_POLICY
    return normalized


def policy_display_name(policy: str) -> str:
    p = normalize_policy(policy)
    meta = POLICY_META.get(p, POLICY_META[DEFAULT_POLICY])
    return f"{meta['version']}-{meta['name_zh']}"


def build_seed_pool(seed_cases: List[dict], difficulty: str = "D5", prefer_unique_initial: bool = True) -> List[dict]:
    diff = (difficulty or "ALL").strip().upper()
    if diff in ("ALL", "*"):
        filtered = [s for s in seed_cases if parse_difficulty(s.get("name", "")) != "Unknown"]
        if not filtered:
            filtered = list(seed_cases)
    elif diff in (">6", "D7+", "GTE_D7"):
        filtered = [s for s in seed_cases if difficulty_rank(parse_difficulty(s.get("name", ""))) >= 7]
    elif diff in ("EASY", "DE"):
        filtered = [s for s in seed_cases if parse_difficulty(s.get("name", "")) == "Easy"]
    else:
        filtered = [s for s in seed_cases if parse_difficulty(s.get("name", "")) == diff]

    if not prefer_unique_initial:
        return filtered

    unique = []
    dup = []
    seen = set()
    for s in filtered:
        key = tuple(s.get("initialGrid", []))
        if key in seen:
            dup.append(s)
        else:
            seen.add(key)
            unique.append(s)
    # "Prefer unique" (not strict): unique first, then duplicates.
    return unique + dup


def build_run_seed_list(seed_cases: List[dict], runs: int, rng: random.Random, balance_all_difficulty: bool = False) -> List[dict]:
    if runs <= 0 or not seed_cases:
        return []
    if balance_all_difficulty:
        buckets: Dict[str, List[dict]] = {}
        for sc in seed_cases:
            d = parse_difficulty(sc.get("name", ""))
            if d == "Unknown":
                continue
            buckets.setdefault(d, []).append(sc)
        if not buckets:
            buckets = {"ALL": list(seed_cases)}

        state: Dict[str, List[dict]] = {}
        for d, arr in buckets.items():
            state[d] = list(arr)
            rng.shuffle(state[d])

        def refill(diff_key: str):
            state[diff_key] = list(buckets[diff_key])
            rng.shuffle(state[diff_key])

        out = []
        diff_keys = list(buckets.keys())
        while len(out) < runs:
            order = list(diff_keys)
            rng.shuffle(order)
            for d in order:
                if len(out) >= runs:
                    break
                if not state[d]:
                    refill(d)
                out.append(state[d].pop())
        return out
    # Minimize duplicates: sample without replacement per cycle, reshuffle next cycle.
    out = []
    n = len(seed_cases)
    while len(out) < runs:
        bucket = list(seed_cases)
        rng.shuffle(bucket)
        take = min(runs - len(out), n)
        out.extend(bucket[:take])
    return out


def deterministic_roll01(seq_index: int, salt: int = 0) -> float:
    x = (seq_index + 1) ^ salt
    x = ((x ^ (x >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    x = x ^ (x >> 16)
    return (x & 0xFFFFFFFF) / 4294967296.0


def load_seed_mole_config(mole_mode: str = MOLE_MODE_CONFIG_FIXED) -> Dict[str, Dict[int, int]]:
    global _SEED_MOLE_CONFIG, _SEED_MOLE_CONFIG_UNIFORM30
    if mole_mode == MOLE_MODE_CONFIG_FIXED_UNIFORM30:
        if _SEED_MOLE_CONFIG_UNIFORM30 is not None:
            return _SEED_MOLE_CONFIG_UNIFORM30
        path = SEED_MOLE_CONFIG_FILE_UNIFORM30
    else:
        if _SEED_MOLE_CONFIG is not None:
            return _SEED_MOLE_CONFIG
        path = SEED_MOLE_CONFIG_FILE

    data: Dict[str, Dict[int, int]] = {}
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                seed = str(row.get("seed", ""))
                items = row.get("moles") or []
                seq_map: Dict[int, int] = {}
                for item in items:
                    try:
                        seq_s, pos_s = str(item).split(",", 1)
                        seq_map[int(seq_s)] = int(pos_s)
                    except Exception:
                        continue
                if seed:
                    data[seed] = seq_map

    if mole_mode == MOLE_MODE_CONFIG_FIXED_UNIFORM30:
        _SEED_MOLE_CONFIG_UNIFORM30 = data
        return _SEED_MOLE_CONFIG_UNIFORM30
    _SEED_MOLE_CONFIG = data
    return _SEED_MOLE_CONFIG


def load_mole_position_config() -> Dict[str, Tuple[int, int]]:
    global _MOLE_POSITION_CONFIG
    if _MOLE_POSITION_CONFIG is not None:
        return _MOLE_POSITION_CONFIG
    pos_map: Dict[str, Tuple[int, int]] = {}
    if MOLE_FIGURE_FILE.exists():
        with MOLE_FIGURE_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        for fig in data.get("figures", []):
            fid = str(fig.get("id", ""))
            size = fig.get("size") or {}
            w = int(size.get("x", 0) or 0)
            h = int(size.get("y", 0) or 0)
            pts = fig.get("points") or []
            if not fid or w <= 0 or h <= 0:
                continue
            for idx, pt in enumerate(pts):
                if pt.get("isActive") and pt.get("hasMole") is True:
                    r = h - 1 - (idx // w)
                    pos_map[fid] = (r, idx % w)
                    break
    _MOLE_POSITION_CONFIG = pos_map
    return _MOLE_POSITION_CONFIG


def point_index_to_pos(shape: List[List[int]], point_index: int) -> Optional[Tuple[int, int]]:
    if point_index is None:
        return None
    h = len(shape)
    w = len(shape[0]) if h else 0
    if h <= 0 or w <= 0:
        return None
    if point_index < 0 or point_index >= (w * h):
        return None
    r = h - 1 - (point_index // w)
    c = point_index % w
    if 0 <= r < h and 0 <= c < w and shape[r][c]:
        return (r, c)
    return None


def build_config_fixed_mole_plan(seed_case: dict, mole_mode: str = MOLE_MODE_CONFIG_FIXED) -> dict:
    block_ids = seed_case.get("blockIds") or []
    n = len(block_ids)
    if n <= 0:
        return {"has_mole": [], "mole_pos_by_seq": {}, "templateId": ""}
    seed_name = str(seed_case.get("name", ""))
    seq_map = load_seed_mole_config(mole_mode).get(seed_name, {})
    has_mole = [False] * n
    mole_pos_by_seq: Dict[int, Tuple[int, int]] = {}
    for seq_index, point_index in seq_map.items():
        if seq_index < 0 or seq_index >= n:
            continue
        shape_id = str(block_ids[seq_index])
        shape = SHAPE_BY_ID.get(shape_id)
        if not shape:
            continue
        pos = point_index_to_pos(shape, point_index)
        if pos is None:
            pos = get_configured_mole_pos(shape_id, shape)
        if pos is None:
            continue
        has_mole[seq_index] = True
        mole_pos_by_seq[seq_index] = pos
    template_id = "seed_moles_uniform30" if mole_mode == MOLE_MODE_CONFIG_FIXED_UNIFORM30 else "seed_moles_config"
    return {"has_mole": has_mole, "mole_pos_by_seq": mole_pos_by_seq, "templateId": template_id}


def get_config_fixed_template_id(seed_case: dict, mole_mode: str = MOLE_MODE_CONFIG_FIXED) -> str:
    return "seed_moles_uniform30" if mole_mode == MOLE_MODE_CONFIG_FIXED_UNIFORM30 else "seed_moles_config"


def get_configured_mole_pos(shape_id: str, shape: List[List[int]]) -> Optional[Tuple[int, int]]:
    pos = load_mole_position_config().get(shape_id)
    if pos is not None:
        r, c = pos
        if 0 <= r < len(shape) and 0 <= c < len(shape[r]) and shape[r][c]:
            return pos
    valid = [(r, c) for r, row in enumerate(shape) for c, v in enumerate(row) if v]
    return valid[0] if valid else None

def count_active_cells(shape: List[List[int]]) -> int:
    return sum(v for row in shape for v in row)


def resolve_mole_mode(mole_mode: str) -> str:
    m = (mole_mode or "").strip().lower()
    if m not in MOLE_MODES:
        m = DEFAULT_MOLE_MODE
    return m


def resolve_game_mode(game_mode: str) -> str:
    mode = (game_mode or "").strip().lower()
    if mode not in GAME_MODES:
        mode = DEFAULT_GAME_MODE
    return mode


def build_seed_mole_plan(seed_case: dict, mole_distribution: str) -> dict:
    cache_key = (
        seed_case.get("name", ""),
        tuple(seed_case.get("blockIds") or []),
        str(mole_distribution),
    )
    cached = _SEED_MOLE_PLAN_CACHE.get(cache_key)
    if cached is not None:
        return cached
    block_ids = seed_case.get("blockIds") or []
    n = len(block_ids)
    if n <= 0:
        return {"has_mole": [], "templateId": ""}
    plan = {
        **build_config_fixed_mole_plan(seed_case, mole_distribution),
    }
    _SEED_MOLE_PLAN_CACHE[cache_key] = plan
    return plan


def can_place(grid: List[List[int]], shape: List[List[int]], r: int, c: int) -> bool:
    for i, row in enumerate(shape):
        for j, v in enumerate(row):
            if not v:
                continue
            nr, nc = r + i, c + j
            if nr < 0 or nc < 0 or nr >= GRID_SIZE or nc >= GRID_SIZE or grid[nr][nc]:
                return False
    return True


def full_rows_cols(grid: List[List[int]]) -> Tuple[List[int], List[int]]:
    rows = [i for i in range(GRID_SIZE) if all(grid[i][c] == 1 for c in range(GRID_SIZE))]
    cols = [i for i in range(GRID_SIZE) if all(grid[r][i] == 1 for r in range(GRID_SIZE))]
    return rows, cols


def simulate_score_mode(
    seed_case: dict,
    rng: random.Random,
    action_seconds: float,
    max_actions: int,
    policy: str = DEFAULT_POLICY,
    collect_trace: bool = False,
) -> dict:
    grid = [[0] * GRID_SIZE for _ in range(GRID_SIZE)]
    initial = seed_case["initialGrid"]
    for r in range(GRID_SIZE):
        bits = initial[r] if r < len(initial) else 0
        for c in range(GRID_SIZE):
            grid[r][c] = 1 if ((bits >> (GRID_SIZE - 1 - c)) & 1) else 0

    block_ids = seed_case["blockIds"]
    if not block_ids:
        raise ValueError(f"seed has empty sequence: {seed_case['name']}")

    seq_cursor = 0
    time_left = TIME_LIMIT
    placed = 0
    clear_events = 0
    rows_cleared = 0
    cols_cleared = 0
    total_score = 0
    placement_score = 0
    clear_score = 0
    streak_bonus_score = 0
    streak = 0
    turns_since_clear = 0
    peak_streak = 0
    trace = []

    def next_piece_triplet() -> List[Optional[Piece]]:
        nonlocal seq_cursor
        pieces: List[Optional[Piece]] = []
        for _ in range(3):
            idx = seq_cursor % len(block_ids)
            sid = block_ids[idx]
            pieces.append(Piece(shape_id=sid, shape=SHAPE_BY_ID[sid], seq_index=seq_cursor, has_mole=False, mole_pos=None))
            seq_cursor += 1
        return pieces

    def apply_shape_and_clear(base_grid: List[List[int]], shape: List[List[int]], rr: int, cc: int):
        temp = [row[:] for row in base_grid]
        for i, row in enumerate(shape):
            for j, v in enumerate(row):
                if v:
                    temp[rr + i][cc + j] = 1
        rows, cols = full_rows_cols(temp)
        if rows or cols:
            for r in rows:
                for c in range(GRID_SIZE):
                    temp[r][c] = 0
            for c in cols:
                for r in range(GRID_SIZE):
                    temp[r][c] = 0
        return temp, rows, cols

    def has_any_placement(base_grid: List[List[int]], shape: List[List[int]]) -> bool:
        for rr in range(GRID_SIZE):
            for cc in range(GRID_SIZE):
                if can_place(base_grid, shape, rr, cc):
                    return True
        return False

    def move_points(fill_cells: int, line_count: int, current_streak: int, current_gap: int):
        if line_count <= 0:
            next_gap = current_gap + 1 if current_streak > 0 else 0
            next_streak = 0 if (current_streak > 0 and next_gap >= 3) else current_streak
            if next_streak == 0:
                next_gap = 0
            return {
                "scored": fill_cells,
                "next_streak": next_streak,
                "next_gap": next_gap,
                "base_place": fill_cells,
                "base_clear": 0,
                "bonus": 0,
            }

        base_place = fill_cells
        base_clear = line_count * 10
        multiplier = current_streak if current_streak > 0 else 1
        scored = (base_place + base_clear) * multiplier
        bonus = scored - base_place - base_clear
        next_streak = current_streak + 1 if current_streak > 0 else 1
        return {
            "scored": scored,
            "next_streak": next_streak,
            "next_gap": 0,
            "base_place": base_place,
            "base_clear": base_clear,
            "bonus": bonus,
        }

    def base_move_detail(base_grid: List[List[int]], pieces: List[Optional[Piece]], pick_idx: int, rr: int, cc: int, current_streak: int, current_gap: int):
        p = pieces[pick_idx]
        assert p is not None
        fill = count_active_cells(p.shape)
        temp, rows, cols = apply_shape_and_clear(base_grid, p.shape, rr, cc)
        lines = len(rows) + len(cols)
        scoring = move_points(fill, lines, current_streak, current_gap)
        remain = [pp for idx, pp in enumerate(pieces) if idx != pick_idx and pp is not None]
        fit_count = sum(1 for rp in remain if has_any_placement(temp, rp.shape))
        free_after = sum(1 for r in range(GRID_SIZE) for c in range(GRID_SIZE) if temp[r][c] == 0)
        near_rows = sum(1 for r in range(GRID_SIZE) if sum(temp[r][c] for c in range(GRID_SIZE)) == GRID_SIZE - 1)
        near_cols = sum(1 for c in range(GRID_SIZE) if sum(temp[r][c] for r in range(GRID_SIZE)) == GRID_SIZE - 1)
        open_rows = sum(1 for r in range(GRID_SIZE) if sum(temp[r][c] for c in range(GRID_SIZE)) >= GRID_SIZE - 2)
        open_cols = sum(1 for c in range(GRID_SIZE) if sum(temp[r][c] for r in range(GRID_SIZE)) >= GRID_SIZE - 2)
        bad_pockets = 0
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if temp[r][c]:
                    continue
                exits = 0
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < GRID_SIZE and 0 <= nc < GRID_SIZE and temp[nr][nc] == 0:
                        exits += 1
                if exits <= 1:
                    bad_pockets += 1
        return {
            "grid_after": temp,
            "rows": rows,
            "cols": cols,
            "lines": lines,
            "fill": fill,
            "move_points": scoring["scored"],
            "next_streak": scoring["next_streak"],
            "next_gap": scoring["next_gap"],
            "base_place": scoring["base_place"],
            "base_clear": scoring["base_clear"],
            "bonus": scoring["bonus"],
            "free_after": free_after,
            "fit_count": fit_count,
            "near_lines": near_rows + near_cols,
            "open_lines": open_rows + open_cols,
            "bad_pockets": bad_pockets,
        }

    def score_survival(detail: dict) -> float:
        return (
            (detail["move_points"] * 16.0)
            + (detail["lines"] * 140.0)
            + (detail["fit_count"] * 80.0)
            + detail["free_after"]
            - (detail["fill"] * 1.5)
        )

    def score_chain(detail: dict, time_ratio: float, current_streak: int, current_gap: int) -> float:
        early_phase = max(0.0, min(1.0, (time_ratio - 0.55) / 0.45))
        late_phase = max(0.0, min(1.0, (0.45 - time_ratio) / 0.45))
        streak_ready = 1 if detail["lines"] > 0 else 0
        preserving_chain = 1 if current_streak > 0 and detail["lines"] > 0 else 0
        breaking_chain = 1 if current_streak > 0 and current_gap >= 1 and detail["lines"] <= 0 else 0
        urgent_rescue = 1 if current_streak > 0 and current_gap >= 2 and detail["lines"] > 0 else 0
        urgent_drop = 1 if current_streak > 0 and current_gap >= 2 and detail["lines"] <= 0 else 0
        fit_penalty = 1 if detail["fit_count"] == 0 else 0
        return (
            (detail["move_points"] * (15.5 + 5.0 * late_phase))
            + (detail["lines"] * (170.0 + 120.0 * late_phase))
            + (detail["bonus"] * (18.0 + 10.0 * late_phase))
            + (detail["next_streak"] * (70.0 + 55.0 * late_phase) * streak_ready)
            + (detail["near_lines"] * (140.0 + 40.0 * late_phase))
            + (detail["open_lines"] * (40.0 + 22.0 * early_phase))
            + (detail["fit_count"] * (76.0 + 18.0 * early_phase))
            + (detail["free_after"] * (1.4 + 0.8 * early_phase))
            + (preserving_chain * (150.0 + 110.0 * late_phase))
            + (urgent_rescue * (240.0 + 180.0 * late_phase))
            - (breaking_chain * (130.0 + 150.0 * late_phase))
            - (urgent_drop * (260.0 + 180.0 * late_phase))
            - (fit_penalty * (360.0 + 240.0 * early_phase))
            - (detail["bad_pockets"] * (28.0 + 22.0 * early_phase))
            - (detail["fill"] * 2.0)
        )

    def score_chain_v2(detail: dict, time_ratio: float, current_streak: int, current_gap: int) -> float:
        early_phase = max(0.0, min(1.0, (time_ratio - 0.58) / 0.42))
        late_phase = max(0.0, min(1.0, (0.42 - time_ratio) / 0.42))
        streak_live = 1 if current_streak > 0 else 0
        chain_hit = 1 if detail["lines"] > 0 else 0
        urgent_keep = 1 if streak_live and current_gap >= 2 and chain_hit else 0
        urgent_fail = 1 if streak_live and current_gap >= 2 and not chain_hit else 0
        soft_fail = 1 if streak_live and current_gap == 1 and not chain_hit else 0
        fit_dead = 1 if detail["fit_count"] == 0 else 0
        line_setup = max(0, detail["near_lines"] - detail["lines"])
        line_pressure = (detail["lines"] * 2) + detail["near_lines"] + (detail["open_lines"] * 0.35)
        board_safety = (detail["fit_count"] * 92.0) + (detail["free_after"] * (1.8 + 0.9 * early_phase))
        return (
            (detail["move_points"] * (17.0 + 7.5 * late_phase))
            + (detail["bonus"] * (24.0 + 13.0 * late_phase))
            + (detail["next_streak"] * (88.0 + 72.0 * late_phase) * chain_hit)
            + (line_pressure * (118.0 + 48.0 * late_phase))
            + (line_setup * (96.0 + 28.0 * early_phase))
            + board_safety
            + (chain_hit * (120.0 + 90.0 * late_phase))
            + (urgent_keep * (320.0 + 180.0 * late_phase))
            - (soft_fail * (120.0 + 80.0 * late_phase))
            - (urgent_fail * (360.0 + 240.0 * late_phase))
            - (fit_dead * (420.0 + 280.0 * early_phase))
            - (detail["bad_pockets"] * (34.0 + 24.0 * early_phase))
            - (detail["fill"] * (2.3 + 0.7 * early_phase))
        )

    def score_human(detail: dict, time_ratio: float, current_streak: int, current_gap: int) -> float:
        late_phase = max(0.0, min(1.0, (0.4 - time_ratio) / 0.4))
        streak_live = 1 if current_streak > 0 else 0
        chain_hit = 1 if detail["lines"] > 0 else 0
        keep_alive = 1 if detail["fit_count"] > 0 else 0
        urgent_keep = 1 if streak_live and current_gap >= 2 and chain_hit else 0
        urgent_drop = 1 if streak_live and current_gap >= 2 and not chain_hit else 0
        return (
            (detail["move_points"] * (9.0 + 2.0 * late_phase))
            + (detail["lines"] * (88.0 + 26.0 * late_phase))
            + (detail["next_streak"] * 42.0 * chain_hit)
            + (detail["near_lines"] * 18.0)
            + (detail["fit_count"] * 46.0)
            + (detail["free_after"] * 1.1)
            + (keep_alive * 42.0)
            + (urgent_keep * 90.0)
            - (urgent_drop * 110.0)
            - (detail["bad_pockets"] * 16.0)
            - (detail["fill"] * 1.7)
        )

    def score_casual(detail: dict, time_ratio: float, current_streak: int, current_gap: int) -> float:
        late_phase = max(0.0, min(1.0, (0.4 - time_ratio) / 0.4))
        chain_hit = 1 if detail["lines"] > 0 else 0
        streak_keep = 1 if current_streak > 0 and chain_hit else 0
        keep_alive = 1 if detail["fit_count"] > 0 else 0
        over_chain = max(0, detail["next_streak"] - 10)
        near_cap = 1 if detail["next_streak"] >= 9 else 0
        return (
            (detail["move_points"] * (8.2 + 1.8 * late_phase))
            + (detail["lines"] * (70.0 + 18.0 * late_phase))
            + (detail["near_lines"] * 14.0)
            + (detail["fit_count"] * 34.0)
            + (detail["free_after"] * 0.8)
            + (keep_alive * 26.0)
            + (streak_keep * 32.0)
            - (near_cap * 46.0)
            - (over_chain * 70.0)
            - (detail["bad_pockets"] * 15.0)
            - (detail["fill"] * 1.8)
        )

    def score_move(mode: str, detail: dict, time_ratio: float, current_streak: int, current_gap: int) -> float:
        if mode == "score_human":
            return score_human(detail, time_ratio, current_streak, current_gap)
        if mode == "score_casual":
            return score_casual(detail, time_ratio, current_streak, current_gap)
        if mode == "score_chain_v2":
            return score_chain_v2(detail, time_ratio, current_streak, current_gap)
        if mode == "score_chain_v3":
            return score_chain_v2(detail, time_ratio, current_streak, current_gap) + (
                detail["near_lines"] * 18.0
            ) + (detail["open_lines"] * 8.0)
        return score_chain(detail, time_ratio, current_streak, current_gap)

    def top_piece_moves(base_grid: List[List[int]], pieces: List[Optional[Piece]], pick_idx: int, current_streak: int, current_gap: int, limit: int, mode: str, time_ratio: float):
        out = []
        piece = pieces[pick_idx]
        assert piece is not None
        for rr in range(GRID_SIZE):
            for cc in range(GRID_SIZE):
                if not can_place(base_grid, piece.shape, rr, cc):
                    continue
                detail = base_move_detail(base_grid, pieces, pick_idx, rr, cc, current_streak, current_gap)
                if mode in SCORE_POLICIES:
                    score = score_move(mode, detail, time_ratio, current_streak, current_gap)
                else:
                    score = score_survival(detail)
                out.append((score, rr, cc, detail))
        out.sort(key=lambda x: x[0], reverse=True)
        return out[:limit]

    def best_future_step(detail: dict, remain_pieces: List[Optional[Piece]], time_ratio: float, mode: str, depth: int) -> float:
        live_pieces = [p for p in remain_pieces if p is not None]
        if depth <= 0 or not live_pieces:
            return 0.0
        best = -1e18
        per_piece_limit = 8 if mode == "score_chain_v3" else (4 if mode in {"score_human", "score_casual"} else 6)
        for pick_idx, piece in enumerate(remain_pieces):
            if piece is None:
                continue
            moves = top_piece_moves(
                detail["grid_after"],
                remain_pieces,
                pick_idx,
                detail["next_streak"],
                detail["next_gap"],
                limit=per_piece_limit,
                mode=mode,
                time_ratio=time_ratio,
            )
            if not moves:
                continue
            if mode == "score_chain_v3" and depth > 1:
                local_best = -1e18
                for move_score, _rr, _cc, child_detail in moves[:4]:
                    child_remain = [pp if idx != pick_idx else None for idx, pp in enumerate(remain_pieces)]
                    future = best_future_step(child_detail, child_remain, time_ratio, mode, depth - 1)
                    local_best = max(local_best, move_score + (0.88 * future))
            else:
                local_best = moves[0][0]
            best = max(best, local_best)
        return best

    def choose_move(base_grid: List[List[int]], pieces: List[Optional[Piece]], current_streak: int, current_gap: int, time_ratio: float):
        policy_mode = normalize_policy(policy)
        moves = []
        for i, piece in enumerate(pieces):
            if piece is None:
                continue
            for rr in range(GRID_SIZE):
                for cc in range(GRID_SIZE):
                    if not can_place(base_grid, piece.shape, rr, cc):
                        continue
                    detail = base_move_detail(base_grid, pieces, i, rr, cc, current_streak, current_gap)
                    if policy_mode in SCORE_POLICIES:
                        score = score_move(policy_mode, detail, time_ratio, current_streak, current_gap)
                    else:
                        score = score_survival(detail)
                    moves.append({"score": score, "tie": rng.random(), "i": i, "r": rr, "c": cc, "detail": detail})

        if not moves:
            return None

        moves.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
        if policy_mode == "survival_mobility":
            return moves[0]
        if policy_mode in SCORE_POLICIES:
            top = moves[: min(8 if policy_mode == "score_casual" else (10 if policy_mode == "score_human" else (18 if policy_mode == "score_chain" else 24)), len(moves))]
            for move in top:
                first = move["detail"]
                remain = [pp if idx != move["i"] else None for idx, pp in enumerate(pieces)]
                future_depth = 1 if policy_mode in {"score_human", "score_casual", "score_chain"} else 2
                future_best = best_future_step(first, remain, time_ratio, policy_mode, future_depth)
                if future_best < -1e17:
                    future_best = first["free_after"] + (first["fit_count"] * 40.0) - (first["bad_pockets"] * 30.0)
                if policy_mode == "score_casual":
                    move["score"] = (
                        move["score"]
                        + (0.22 * future_best)
                        + (first["fit_count"] * 8.0)
                        + (first["near_lines"] * 6.0)
                        - (max(0, first["next_streak"] - 10) * 55.0)
                        - (first["bad_pockets"] * 8.0)
                    )
                elif policy_mode == "score_human":
                    move["score"] = (
                        move["score"]
                        + (0.34 * future_best)
                        + (first["fit_count"] * 10.0)
                        + (first["near_lines"] * 8.0)
                        - (first["bad_pockets"] * 10.0)
                    )
                elif policy_mode == "score_chain":
                    move["score"] = (
                        move["score"]
                        + (0.76 * future_best)
                        + (first["near_lines"] * 22.0)
                        - (first["bad_pockets"] * 18.0)
                    )
                elif policy_mode == "score_chain_v2":
                    move["score"] = (
                        move["score"]
                        + (0.94 * future_best)
                        + (first["next_streak"] * 26.0)
                        + (first["fit_count"] * 18.0)
                        - (first["bad_pockets"] * 22.0)
                    )
                else:
                    move["score"] = (
                        move["score"]
                        + (1.08 * future_best)
                        + (first["next_streak"] * 34.0)
                        + (first["near_lines"] * 24.0)
                        + (first["fit_count"] * 22.0)
                        - (first["bad_pockets"] * 24.0)
                    )
            if policy_mode == "score_casual":
                top.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
                shortlist = top[: min(4, len(top))]
                if len(shortlist) > 1 and rng.random() < 0.24:
                    return shortlist[min(len(shortlist) - 1, int(rng.random() * len(shortlist)))]
                return shortlist[0]
            top.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
            return top[0]

        top = moves[: min(24, len(moves))]
        for move in top:
            first = move["detail"]
            remain = [pp if idx != move["i"] else None for idx, pp in enumerate(pieces)]
            second_best = best_future_step(first, remain, time_ratio, policy_mode, 1)
            if second_best < -1e17:
                second_best = first["free_after"] + (first["fit_count"] * 40.0)
            if policy_mode == "lookahead_2ply":
                move["score"] = move["score"] + (0.68 * second_best) + (first["fit_count"] * 12.0)
            else:
                move["score"] = move["score"] + (0.82 * second_best) + (first["fit_count"] * 16.0)

        top.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
        return top[0]

    pieces = next_piece_triplet()
    actions = 0
    result = "NoMoves"
    policy_mode = normalize_policy(policy)

    while actions < max_actions and time_left > 0:
        choice = choose_move(grid, pieces, streak, turns_since_clear, max(0.0, min(1.0, time_left / TIME_LIMIT)))
        if choice is None:
            result = "NoMoves"
            break

        piece = pieces[choice["i"]]
        assert piece is not None
        detail = choice["detail"]
        grid = detail["grid_after"]
        placed += 1
        actions += 1
        time_left -= action_seconds
        total_score += detail["move_points"]
        placement_score += detail["base_place"]
        clear_score += detail["base_clear"]
        streak_bonus_score += detail["bonus"]
        trace.append(
            {
                "turn": actions,
                "pieceIndex": choice["i"],
                "piece": piece.shape_id,
                "pieceSeqIndex": piece.seq_index,
                "place": [choice["r"], choice["c"]],
                "fill": detail["fill"],
                "lines": detail["lines"],
                "clearedRows": detail["rows"],
                "clearedCols": detail["cols"],
                "gained": detail["move_points"],
                "basePlace": detail["base_place"],
                "baseClear": detail["base_clear"],
                "streakBonus": detail["bonus"],
                "streakAfter": detail["next_streak"],
                "turnsSinceClearAfter": detail["next_gap"],
                "scoreTotal": total_score,
                "timeLeft": max(0.0, time_left),
            }
        )

        if detail["lines"] > 0:
            clear_events += 1
            rows_cleared += len(detail["rows"])
            cols_cleared += len(detail["cols"])
            streak = detail["next_streak"]
            turns_since_clear = 0
            peak_streak = max(peak_streak, streak)
        else:
            streak = detail["next_streak"]
            turns_since_clear = detail["next_gap"]

        pieces[choice["i"]] = None
        if all(p is None for p in pieces):
            pieces = next_piece_triplet()

        if time_left <= 0:
            result = "TimeUp"
            break
        if choose_move(grid, pieces, streak, turns_since_clear, max(0.0, min(1.0, time_left / TIME_LIMIT))) is None:
            result = "NoMoves"
            break
    else:
        if time_left <= 0:
            result = "TimeUp"
        elif actions >= max_actions:
            result = "ActionLimit"

    out = {
        "seed": seed_case["name"],
        "templateId": "",
        "difficulty": parse_difficulty(seed_case["name"]),
        "mode": GAME_MODE_SCORE,
        "result": result,
        "score": total_score,
        "scoreFromPlacement": placement_score,
        "scoreFromLines": clear_score,
        "scoreFromStreakBonus": streak_bonus_score,
        "blocksPlaced": placed,
        "clearEvents": clear_events,
        "rowsCleared": rows_cleared,
        "colsCleared": cols_cleared,
        "remainingTime": max(0.0, time_left),
        "peakStreak": peak_streak,
        "stake": 0.0,
        "earned": 0.0,
        "rtp": 0.0,
        "policy": policy_display_name(policy_mode),
        "policyKey": policy_mode,
    }
    if collect_trace:
        out["trace"] = trace
    return out


def simulate(
    seed_case: dict,
    rng: random.Random,
    entry_fee: float,
    action_seconds: float,
    max_actions: int,
    goal_target: int = 12,
    max_moles_cap: int = 20,
    policy: str = "legacy",
    collect_trace: bool = False,
    mole_reward_rate: float = MOLE_REWARD_RATE,
    mole_mode: str = DEFAULT_MOLE_MODE,
    game_mode: str = DEFAULT_GAME_MODE,
) -> dict:
    game_mode = resolve_game_mode(game_mode)
    policy = policy_for_game_mode(policy, game_mode)
    if game_mode == GAME_MODE_SCORE:
        return simulate_score_mode(
            seed_case=seed_case,
            rng=rng,
            action_seconds=action_seconds,
            max_actions=max_actions,
            policy=policy,
            collect_trace=collect_trace,
        )

    grid = [[0] * GRID_SIZE for _ in range(GRID_SIZE)]
    holes = [[0] * GRID_SIZE for _ in range(GRID_SIZE)]
    hole_visits = [[0] * GRID_SIZE for _ in range(GRID_SIZE)]
    hole_block = [[-1] * GRID_SIZE for _ in range(GRID_SIZE)]
    moles: List[Mole] = []
    time_left = TIME_LIMIT
    seq_cursor = 0
    result = "Fail"
    block_entity_id = 0
    placed = 0
    clear_events = 0
    captured = 0
    spawned = 0
    max_alive_moles = 0
    max_no_mole_place_streak = 0
    current_no_mole_place_streak = 0
    rows_cleared = 0
    cols_cleared = 0
    cells_cleared = 0

    initial = seed_case["initialGrid"]
    for r in range(GRID_SIZE):
        bits = initial[r] if r < len(initial) else 0
        for c in range(GRID_SIZE):
            grid[r][c] = 1 if ((bits >> (GRID_SIZE - 1 - c)) & 1) else 0

    block_ids = seed_case["blockIds"]
    if not block_ids:
        raise ValueError(f"seed has empty sequence: {seed_case['name']}")

    multiplier = FIXED_RETURN_MULTIPLIER
    max_moles_cap = max(1, int(max_moles_cap))
    mole_reward_rate = max(0.0, float(mole_reward_rate))
    mole_mode = resolve_mole_mode(mole_mode)
    mole_reward = entry_fee * mole_reward_rate
    max_reward = max_moles_cap * mole_reward
    seed_mole_plan = build_seed_mole_plan(seed_case, mole_mode)
    seed_has_mole = seed_mole_plan["has_mole"]
    seed_mole_pos_by_seq = seed_mole_plan.get("mole_pos_by_seq", {})
    seed_template_id = seed_mole_plan.get("templateId", "")

    def next_piece_triplet() -> List[Piece]:
        nonlocal seq_cursor
        pieces = []
        for _ in range(3):
            idx = seq_cursor % len(block_ids)
            seq = seq_cursor
            sid = block_ids[idx]
            shape = SHAPE_BY_ID[sid]
            has_mole = bool(seed_has_mole[idx]) if idx < len(seed_has_mole) else False
            pieces.append(Piece(shape_id=sid, shape=shape, seq_index=seq, has_mole=has_mole, mole_pos=None))
            seq_cursor += 1

        for p in pieces:
            if p.has_mole:
                seq_mod = p.seq_index % len(block_ids)
                p.mole_pos = seed_mole_pos_by_seq.get(seq_mod) or get_configured_mole_pos(p.shape_id, p.shape)
            else:
                p.has_mole = False
                p.mole_pos = None
        return pieces

    def apply_piece(p: Piece, rr: int, cc: int):
        nonlocal block_entity_id, spawned, placed, max_alive_moles, max_no_mole_place_streak, current_no_mole_place_streak
        placed += 1
        if p.has_mole:
            current_no_mole_place_streak = 0
        else:
            current_no_mole_place_streak += 1
            max_no_mole_place_streak = max(max_no_mole_place_streak, current_no_mole_place_streak)
        local_block_id = block_entity_id
        block_entity_id += 1
        for i, row in enumerate(p.shape):
            for j, v in enumerate(row):
                if not v:
                    continue
                r, c = rr + i, cc + j
                grid[r][c] = 1
                if p.has_mole:
                    holes[r][c] = 1
                    hole_block[r][c] = local_block_id
                    hole_visits[r][c] = 0
        if p.has_mole and p.mole_pos is not None:
            mr, mc = p.mole_pos
            moles.append(Mole(rr + mr, cc + mc, local_block_id, 1))
            spawned += 1
            max_alive_moles = max(max_alive_moles, len(moles))

    def clear_and_capture():
        nonlocal clear_events, captured, rows_cleared, cols_cleared, cells_cleared
        rows, cols = full_rows_cols(grid)
        if not rows and not cols:
            return {"did_clear": False, "rows": [], "cols": [], "captured": 0}
        clear_events += 1
        rows_cleared += len(rows)
        cols_cleared += len(cols)
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if r in rows or c in cols:
                    cells_cleared += 1
        captured_this = 0
        keep = []
        for m in moles:
            if m.r in rows or m.c in cols:
                captured += 1
                captured_this += 1
            else:
                keep.append(m)
        moles[:] = keep
        for r in rows:
            for c in range(GRID_SIZE):
                grid[r][c] = 0
                holes[r][c] = 0
                hole_visits[r][c] = 0
                hole_block[r][c] = -1
        for c in cols:
            for r in range(GRID_SIZE):
                grid[r][c] = 0
                holes[r][c] = 0
                hole_visits[r][c] = 0
                hole_block[r][c] = -1
        return {"did_clear": True, "rows": rows, "cols": cols, "captured": captured_this}

    def move_moles():
        for m in moles:
            if m.freeze_turns > 0:
                m.freeze_turns -= 1
                continue
            candidates = []
            for order, (dr, dc) in enumerate([(0, 1), (1, 0), (0, -1), (-1, 0)]):
                nr, nc = m.r + dr, m.c + dc
                if nr < 0 or nc < 0 or nr >= GRID_SIZE or nc >= GRID_SIZE:
                    continue
                if not holes[nr][nc]:
                    continue
                if hole_block[nr][nc] != m.block_id:
                    continue
                candidates.append((hole_visits[nr][nc], order, nr, nc))
            if candidates:
                _, _, nr, nc = min(candidates)
                m.r, m.c = nr, nc
                hole_visits[nr][nc] += 1

        reachable = [[False] * GRID_SIZE for _ in range(GRID_SIZE)]
        q = [(m.r, m.c, m.block_id) for m in moles]
        for r, c, _ in q:
            reachable[r][c] = True
        qi = 0
        while qi < len(q):
            r, c, bid = q[qi]
            qi += 1
            for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
                nr, nc = r + dr, c + dc
                if nr < 0 or nc < 0 or nr >= GRID_SIZE or nc >= GRID_SIZE:
                    continue
                if reachable[nr][nc] or not holes[nr][nc] or hole_block[nr][nc] != bid:
                    continue
                reachable[nr][nc] = True
                q.append((nr, nc, bid))

        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if holes[r][c] and not reachable[r][c]:
                    holes[r][c] = 0
                    hole_visits[r][c] = 0
                    hole_block[r][c] = -1

    def predict(piece: Piece, rr: int, cc: int) -> Tuple[int, int, int]:
        temp = [row[:] for row in grid]
        for i, row in enumerate(piece.shape):
            for j, v in enumerate(row):
                if v:
                    temp[rr + i][cc + j] = 1
        rows, cols = full_rows_cols(temp)
        clear_cells = 0
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if r in rows or c in cols:
                    clear_cells += 1
        cap = sum(1 for m in moles if m.r in rows or m.c in cols)
        return cap, clear_cells, len(rows) + len(cols)

    def apply_shape_and_clear(base_grid: List[List[int]], shape: List[List[int]], rr: int, cc: int):
        temp = [row[:] for row in base_grid]
        for i, row in enumerate(shape):
            for j, v in enumerate(row):
                if v:
                    temp[rr + i][cc + j] = 1
        rows, cols = full_rows_cols(temp)
        clear_cells = 0
        if rows or cols:
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    if r in rows or c in cols:
                        clear_cells += 1
            for r in rows:
                for c in range(GRID_SIZE):
                    temp[r][c] = 0
            for c in cols:
                for r in range(GRID_SIZE):
                    temp[r][c] = 0
        return temp, rows, cols, clear_cells

    def count_piece_placements(base_grid: List[List[int]], piece: Piece) -> int:
        cnt = 0
        for rr in range(GRID_SIZE):
            for cc in range(GRID_SIZE):
                if can_place(base_grid, piece.shape, rr, cc):
                    cnt += 1
        return cnt

    def base_move_score(base_grid: List[List[int]], pieces: List[Piece], pick_idx: int, rr: int, cc: int, cap_override: Optional[int] = None):
        p = pieces[pick_idx]
        fill = count_active_cells(p.shape)
        temp, rows, cols, clear_cells = apply_shape_and_clear(base_grid, p.shape, rr, cc)
        lines = len(rows) + len(cols)
        cap = cap_override if cap_override is not None else sum(1 for m in moles if m.r in rows or m.c in cols)
        free_after = sum(1 for r in range(GRID_SIZE) for c in range(GRID_SIZE) if temp[r][c] == 0)
        remain = [pp for i2, pp in enumerate(pieces) if i2 != pick_idx and pp is not None]
        mobility = sum(count_piece_placements(temp, rp) for rp in remain)
        min_fit = min((count_piece_placements(temp, rp) for rp in remain), default=12)
        return {
            "grid_after": temp,
            "rows": rows,
            "cols": cols,
            "cap": cap,
            "lines": lines,
            "clear_cells": clear_cells,
            "fill": fill,
            "free_after": free_after,
            "mobility": mobility,
            "min_fit": min_fit,
        }

    def score_survival(detail: dict) -> float:
        return (
            (detail["cap"] * 1800)
            + (detail["lines"] * 180)
            + (detail["clear_cells"] * 3)
            + (detail["mobility"] * 2)
            + detail["free_after"]
            + (detail["min_fit"] * 4)
            - (detail["fill"] * 2)
        )

    def score_adaptive(detail: dict) -> float:
        goal_progress = 0.0 if goal_target <= 0 else min(1.0, captured / max(1, goal_target))
        cap_w = 1700 + (700 * goal_progress)
        line_w = 160 + (80 * goal_progress)
        mobility_w = 3.2 - (1.4 * goal_progress)
        min_fit_w = 24.0 - (8.0 * goal_progress)
        return (
            (detail["cap"] * cap_w)
            + (detail["lines"] * line_w)
            + (detail["clear_cells"] * 3.3)
            + (detail["mobility"] * mobility_w)
            + (detail["min_fit"] * min_fit_w)
            + (detail["free_after"] * 1.1)
            - (detail["fill"] * 2.5)
        )

    def top_piece_moves(base_grid: List[List[int]], pieces_local: List[Piece], pick_idx: int, cap_override: int, limit: int, use_adaptive: bool):
        out = []
        piece = pieces_local[pick_idx]
        for rr in range(GRID_SIZE):
            for cc in range(GRID_SIZE):
                if not can_place(base_grid, piece.shape, rr, cc):
                    continue
                d = base_move_score(base_grid, pieces_local, pick_idx, rr, cc, cap_override=cap_override)
                sc = score_adaptive(d) if use_adaptive else score_survival(d)
                out.append((sc, rr, cc, d))
        out.sort(key=lambda x: x[0], reverse=True)
        return out[:limit]

    def best_second_step(first_detail: dict, remain_pieces: List[Piece], alive_after_first: List[Mole]) -> float:
        second_best = -1e9
        for j, p2 in enumerate(remain_pieces):
            if p2 is None:
                continue
            for r2 in range(GRID_SIZE):
                for c2 in range(GRID_SIZE):
                    if not can_place(first_detail["grid_after"], p2.shape, r2, c2):
                        continue
                    after2, rows2, cols2, clear2 = apply_shape_and_clear(first_detail["grid_after"], p2.shape, r2, c2)
                    cap2 = sum(1 for mol in alive_after_first if mol.r in rows2 or mol.c in cols2)
                    rem2 = [pp if idx != j else None for idx, pp in enumerate(remain_pieces)]
                    rem2 = [x for x in rem2 if x is not None]
                    mobility2 = 0
                    min_fit2 = 12
                    for rp in rem2:
                        cnt = count_piece_placements(after2, rp)
                        mobility2 += cnt
                        min_fit2 = min(min_fit2, cnt)
                    free2 = sum(1 for r3 in range(GRID_SIZE) for c3 in range(GRID_SIZE) if after2[r3][c3] == 0)
                    second_score = (
                        cap2 * 1400
                        + (len(rows2) + len(cols2)) * 160
                        + clear2 * 2
                        + mobility2 * 2
                        + min_fit2 * 8
                        + free2
                    )
                    if second_score > second_best:
                        second_best = second_score
        return second_best

    def best_triplet_continuation(first_detail: dict, remain_pieces: List[Piece]) -> float:
        pieces_left = [p for p in remain_pieces if p is not None]
        if not pieces_left:
            return 0.0

        best = -1e9
        for first_idx in range(len(pieces_left)):
            first_moves = top_piece_moves(
                first_detail["grid_after"],
                pieces_left,
                first_idx,
                cap_override=0,
                limit=9,
                use_adaptive=True,
            )
            if not first_moves:
                continue
            for sc_a, _, _, d_a in first_moves:
                remaining_after_a = [p for idx, p in enumerate(pieces_left) if idx != first_idx]
                if not remaining_after_a:
                    best = max(best, sc_a)
                    continue
                second_moves = top_piece_moves(
                    d_a["grid_after"],
                    remaining_after_a,
                    0,
                    cap_override=0,
                    limit=9,
                    use_adaptive=True,
                )
                if not second_moves:
                    total = sc_a - 2200
                else:
                    total = sc_a + 0.88 * second_moves[0][0]
                best = max(best, total)
        return best

    def all_moves(pieces: List[Piece], policy_mode: str = DEFAULT_POLICY):
        mode = normalize_policy(policy_mode)
        moves = []

        for i, p in enumerate(pieces):
            if p is None:
                continue
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    if not can_place(grid, p.shape, r, c):
                        continue
                    cap, cells, lines = predict(p, r, c)
                    fill = count_active_cells(p.shape)
                    detail = base_move_score(grid, pieces, i, r, c, cap_override=cap)

                    if mode == "survival_mobility":
                        score = score_survival(detail)
                    else:
                        score = score_survival(detail)
                    moves.append({"score": score, "tie": rng.random(), "i": i, "r": r, "c": c, "detail": detail})

        if mode == "survival_mobility" or not moves:
            return [(m["score"], m["tie"], m["i"], m["r"], m["c"]) for m in moves]

        moves.sort(key=lambda m: (m["score"], m["tie"]), reverse=True)
        top = moves[: min(30, len(moves))]

        for m in top:
            i, rr, cc = m["i"], m["r"], m["c"]
            first = m["detail"] or base_move_score(grid, pieces, i, rr, cc)
            remain_pieces = [pp if idx != i else None for idx, pp in enumerate(pieces)]
            alive_after_first = [mol for mol in moles if not (mol.r in first["rows"] or mol.c in first["cols"])]

            if mode == "lookahead_2ply":
                second_best = best_second_step(first, remain_pieces, alive_after_first)
                if second_best < -1e8:
                    second_best = first["free_after"] + first["mobility"]
                m["score"] = m["score"] + (0.62 * second_best) + (first["min_fit"] * 18)
            else:  # triplet_beam: newest
                second_best = best_second_step(first, remain_pieces, alive_after_first)
                if second_best < -1e8:
                    second_best = first["free_after"] + first["mobility"]
                third_best = best_triplet_continuation(first, remain_pieces)
                if third_best < -1e8:
                    third_best = second_best
                m["score"] = (
                    score_adaptive(first)
                    + (0.58 * second_best)
                    + (0.44 * third_best)
                    + (first["min_fit"] * 20)
                )

        return [(m["score"], m["tie"], m["i"], m["r"], m["c"]) for m in moves]

    pieces = next_piece_triplet()
    actions = 0
    trace = []

    def snapshot_board() -> List[str]:
        chars = [["." for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if grid[r][c]:
                    chars[r][c] = "#"
                if holes[r][c]:
                    chars[r][c] = "o"
        for m in moles:
            chars[m.r][m.c] = "M"
        return ["".join(row) for row in chars]

    policy_mode = normalize_policy(policy)
    while actions < max_actions:
        moves = all_moves(pieces, policy_mode)
        if not moves:
            break
        score, tie, i, r, c = max(moves)
        chosen = pieces[i]
        pred_cap, pred_cells, pred_lines = predict(chosen, r, c)
        apply_piece(chosen, r, c)
        pieces[i] = None
        if all(p is None for p in pieces):
            pieces = next_piece_triplet()

        clear_info = clear_and_capture()
        move_moles()
        max_alive_moles = max(max_alive_moles, len(moles))
        actions += 1
        time_left -= action_seconds
        trace.append(
            {
                "turn": actions,
                "piece": chosen.shape_id,
                "place": [r, c],
                "score": score,
                "predictedCapture": pred_cap,
                "predictedLines": pred_lines,
                "predictedClearedCells": pred_cells,
                "clearedRows": clear_info["rows"],
                "clearedCols": clear_info["cols"],
                "capturedThisTurn": clear_info["captured"],
                "capturedTotal": captured,
                "molesAlive": len(moles),
                "timeLeft": max(0.0, time_left),
                "board": snapshot_board(),
            }
        )
        earned = min(captured * mole_reward, max_reward)
        if earned >= max_reward:
            result = "MaxWin"
            break
        if time_left <= 0:
            result = "GoalWin" if captured >= goal_target else "Fail"
            break
        if not all_moves(pieces, policy_mode):
            result = "GoalWin" if captured >= goal_target else "Fail"
            break
    else:
        earned = min(captured * mole_reward, max_reward)
        result = "GoalWin" if captured >= goal_target else "Fail"

    earned = min(captured * mole_reward, max_reward)
    if earned >= max_reward:
        result = "MaxWin"

    earned_out = round(0.0 if result == "Fail" else earned, 2)
    reward_per_mole_out = round(mole_reward, 2)
    max_reward_out = round(max_reward, 2)
    out = {
        "seed": seed_case["name"],
        "templateId": seed_template_id,
        "difficulty": parse_difficulty(seed_case["name"]),
        "mode": GAME_MODE_MOLE,
        "result": result,
        "stake": entry_fee,
        "earned": earned_out,
        "rtp": round((earned_out / entry_fee) if entry_fee > 0 else 0.0, 4),
        "blocksPlaced": placed,
        "clearEvents": clear_events,
        "rowsCleared": rows_cleared,
        "colsCleared": cols_cleared,
        "clearedCells": cells_cleared,
        "molesSpawned": spawned,
        "molesCaptured": captured,
        "maxAliveMoles": max_alive_moles,
        "maxNoMolePlaceStreak": max(max_no_mole_place_streak, current_no_mole_place_streak),
        "remainingTime": -1 if math.isinf(time_left) else max(0.0, time_left),
        "policy": policy_display_name(policy_mode),
        "policyKey": policy_mode,
        "goalTarget": goal_target,
        "maxMolesCap": max_moles_cap,
        "moleSpawnRate": 0.30 if mole_mode == MOLE_MODE_CONFIG_FIXED_UNIFORM30 else (32.0 / 120.0),
        "moleMode": mole_mode,
        "moleRewardRate": mole_reward_rate,
        "rewardPerMoleDollar": reward_per_mole_out,
        "maxReward": max_reward_out,
    }
    if collect_trace:
        out["trace"] = trace
    return out


def load_seed_cases(seeds_dir: Path, max_seeds: int = 0) -> List[dict]:
    if seeds_dir.name != "ExportSeeds" and (seeds_dir / "ExportSeeds").is_dir():
        seeds_dir = seeds_dir / "ExportSeeds"
    cache_key = (str(seeds_dir.resolve()), int(max_seeds or 0))
    cached = _SEED_CASES_CACHE.get(cache_key)
    if cached is not None:
        return list(cached)

    def stable_name_hash(name: str) -> int:
        # Deterministic lightweight hash; used to avoid lexicographic sampling bias.
        x = 2166136261
        for ch in name:
            x ^= ord(ch)
            x = (x * 16777619) & 0xFFFFFFFF
        return x

    out = []
    files = sorted(seeds_dir.glob("*.jsonl"))
    if max_seeds and max_seeds > 0 and len(files) > max_seeds:
        # Deterministically "shuffle" by filename hash before truncation so sampled seeds
        # are not concentrated in contiguous board ranges.
        files = sorted(files, key=lambda p: stable_name_hash(p.name))[:max_seeds]
    for p in files:
        with p.open("r", encoding="utf-8") as f:
            line = f.readline().strip()
            if not line:
                continue
            d = json.loads(line)
            out.append(
                {
                    "file": p.name,
                    "name": d.get("case_hash", p.stem),
                    "initialGrid": d.get("initial_grid", [0] * GRID_SIZE),
                    "blockIds": [x.get("block_id") for x in d.get("block_sequence", []) if x.get("block_id")],
                }
            )
    _SEED_CASES_CACHE[cache_key] = list(out)
    return out


def summarize(rows: List[dict]):
    if not rows:
        print("No rows.")
        return
    mode = str(rows[0].get("mode", GAME_MODE_MOLE))
    if mode == GAME_MODE_SCORE:
        scores = [float(r.get("score", 0.0) or 0.0) for r in rows]
        avg_score = sum(scores) / len(scores)
        best_score = max(scores) if scores else 0.0
        avg_blocks = sum(float(r.get("blocksPlaced", 0.0) or 0.0) for r in rows) / len(rows)
        avg_peak_streak = sum(float(r.get("peakStreak", 0.0) or 0.0) for r in rows) / len(rows)
        print(f"matches: {len(rows)}")
        print(f"avg-score: {avg_score:.2f}")
        print(f"best-score: {best_score:.2f}")
        print(f"avg-blocksPlaced: {avg_blocks:.2f}")
        print(f"avg-peakStreak: {avg_peak_streak:.2f}")
        print("\nby difficulty:")
        by_diff: Dict[str, List[dict]] = {}
        for r in rows:
            by_diff.setdefault(r["difficulty"], []).append(r)
        for diff in sorted(by_diff.keys()):
            rs = by_diff[diff]
            diff_scores = [float(x.get("score", 0.0) or 0.0) for x in rs]
            diff_blocks = sum(float(x.get("blocksPlaced", 0.0) or 0.0) for x in rs) / len(rs)
            print(f"{diff:>7}  n={len(rs):5d}  avgScore={sum(diff_scores)/len(rs):.2f}  best={max(diff_scores):.2f}  avgBlocks={diff_blocks:.2f}")
        return

    total_stake = sum(r["stake"] for r in rows)
    total_earned = sum(r["earned"] for r in rows)
    win = sum(1 for r in rows if r["result"] != "Fail")
    print(f"matches: {len(rows)}")
    print(f"win-rate: {win/len(rows):.3f}")
    print(f"RTP: {total_earned/total_stake:.3f}  (earned={total_earned:.2f}, stake={total_stake:.2f})")

    by_diff: Dict[str, List[dict]] = {}
    for r in rows:
        by_diff.setdefault(r["difficulty"], []).append(r)
    print("\nby difficulty:")
    for diff in sorted(by_diff.keys()):
        rs = by_diff[diff]
        st = sum(x["stake"] for x in rs)
        ea = sum(x["earned"] for x in rs)
        wr = sum(1 for x in rs if x["result"] != "Fail") / len(rs)
        print(f"{diff:>7}  n={len(rs):5d}  win={wr:.3f}  RTP={ea/st:.3f}  stake={st:.2f}  earned={ea:.2f}")


def main():
    ap = argparse.ArgumentParser(description="Block+Mole simulator over ExportSeeds.")
    ap.add_argument("--seeds-dir", default="/Users/chase.wang/Documents/New project 13/ExportSeeds", help="Directory containing *.jsonl seeds")
    ap.add_argument("--runs", type=int, default=100, help="Number of simulated matches (0 = one per seed)")
    ap.add_argument("--entry-fee", type=float, default=1.0)
    ap.add_argument("--goal-target", type=int, default=12, help="Required mole captures to count as clear")
    ap.add_argument("--max-moles", type=int, default=20, help="Mole capture cap for max reward")
    ap.add_argument("--mole-mode", default=DEFAULT_MOLE_MODE, choices=sorted(MOLE_MODES), help="Mole generation mode")
    ap.add_argument("--game-mode", default=DEFAULT_GAME_MODE, choices=sorted(GAME_MODES), help="Simulation mode")
    ap.add_argument("--mole-reward-rate", type=float, default=MOLE_REWARD_RATE, help="Single-mole reward coefficient vs entry fee")
    ap.add_argument("--difficulty", default="D5", help="Difficulty filter, e.g. D5/Easy/R14/ALL")
    ap.add_argument(
        "--prefer-unique-initial",
        dest="prefer_unique_initial",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Prefer different initial boards first",
    )
    ap.add_argument(
        "--policy",
        default=DEFAULT_POLICY,
        help="策略: V2-生存机动 / V3-双步前瞻 / V4-三块束搜索（仍支持 improved/latest）",
    )
    ap.add_argument("--action-seconds", type=float, default=2.0, help="Seconds consumed per placement")
    ap.add_argument("--max-actions", type=int, default=150)
    ap.add_argument("--rng-seed", type=int, default=20260302)
    ap.add_argument("--max-seeds", type=int, default=10000, help="Load first N seed files (0 = all)")
    ap.add_argument(
        "--all-balanced",
        dest="all_balanced",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="When difficulty=ALL, sample seeds with balanced difficulty buckets",
    )
    ap.add_argument("--out-csv", default="", help="Optional output CSV path")
    args = ap.parse_args()
    policy = policy_for_game_mode(args.policy, args.game_mode)

    t0 = time.perf_counter()
    seeds_dir = Path(args.seeds_dir)
    seed_cases = load_seed_cases(seeds_dir, args.max_seeds)
    seed_cases = build_seed_pool(seed_cases, args.difficulty, args.prefer_unique_initial)
    if not seed_cases:
        raise SystemExit(f"No seeds after filtering. dir={seeds_dir}, difficulty={args.difficulty}")

    rng = random.Random(args.rng_seed)
    rows = []
    if args.runs and args.runs > 0:
        balance_all = args.all_balanced and (str(args.difficulty).strip().upper() == "ALL")
        for sc in build_run_seed_list(seed_cases, args.runs, rng, balance_all):
            rows.append(
                simulate(
                    sc,
                    rng,
                    args.entry_fee,
                    args.action_seconds,
                    args.max_actions,
                    args.goal_target,
                    args.max_moles,
                    policy,
                    False,
                    args.mole_reward_rate,
                    args.mole_mode,
                    args.game_mode,
                )
            )
    else:
        for sc in seed_cases:
            rows.append(
                simulate(
                    sc,
                    rng,
                    args.entry_fee,
                    args.action_seconds,
                    args.max_actions,
                    args.goal_target,
                    args.max_moles,
                    policy,
                    False,
                    args.mole_reward_rate,
                    args.mole_mode,
                    args.game_mode,
                )
            )

    elapsed = time.perf_counter() - t0
    summarize(rows)
    print(f"duration: {elapsed:.3f}s")

    if args.out_csv:
        fieldnames = list(rows[0].keys())
        with open(args.out_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)
        print(f"\nSaved: {args.out_csv}")


if __name__ == "__main__":
    main()
