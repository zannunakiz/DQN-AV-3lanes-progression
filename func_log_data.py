import csv
import json
import math
import os

from func_scale import to_kmh
from func_ttc import summarize_ttc_samples


MOVING_DATA_CSV_NAME = "movingData.csv"
MOVING_DATA_CSV_HEADERS = [
    "episode",
    "mov_avgttc",
    "mov_speed",
    "mov_angle",
    "mov_posx",
]


def format_avg_speed(speed_samples) -> str:
    values = [float(value) for value in speed_samples if _is_finite(value)]
    if not values:
        return "0.0"
    return f"{(sum(values) / len(values)):.1f}"


def format_avg_inference_time(inference_time_ms_samples) -> str:
    values = [
        float(value) for value in inference_time_ms_samples if _is_finite(value)
    ]
    if not values:
        return "0.0000"
    return f"{(sum(values) / len(values)):.4f}"


def new_moving_data_track() -> dict:
    return {
        "mov_avgttc": [],
        "mov_speed": [],
        "mov_angle": [],
        "mov_posx": [],
    }


def should_track_moving_frame(frame_number, interval) -> bool:
    try:
        frame = int(frame_number)
        interval = int(interval)
    except (TypeError, ValueError):
        return False
    return interval > 0 and frame > 0 and frame % interval == 0


def append_moving_data_sample(track: dict, env, ttc_samples) -> None:
    if track is None:
        return

    ttc_summary = summarize_ttc_samples(ttc_samples)
    track.setdefault("mov_avgttc", []).append(
        _rounded_or_none(ttc_summary.get("avg_ttc"), 2)
    )
    track.setdefault("mov_speed", []).append(
        _rounded_or_none(to_kmh(getattr(env, "car_speed", 0.0)), 1)
    )
    track.setdefault("mov_angle", []).append(
        _rounded_or_none(_vehicle_relative_angle(env), 1)
    )
    track.setdefault("mov_posx", []).append(
        _rounded_or_none(getattr(env, "car_x", 0.0), 1)
    )


def build_moving_data_row(episode: int, track: dict) -> dict:
    track = track or new_moving_data_track()
    return {
        "episode": int(episode),
        "mov_avgttc": _json_array(track.get("mov_avgttc", []), 2),
        "mov_speed": _json_array(track.get("mov_speed", []), 1),
        "mov_angle": _json_array(track.get("mov_angle", []), 1),
        "mov_posx": _json_array(track.get("mov_posx", []), 1),
    }


def get_moving_data_csv_path(base_csv_path=None, base_dir=None) -> str:
    if base_csv_path:
        directory = os.path.dirname(os.path.abspath(base_csv_path))
    elif base_dir:
        directory = os.path.abspath(base_dir)
    else:
        directory = os.getcwd()
    return os.path.join(directory, MOVING_DATA_CSV_NAME)


def save_moving_data_csv(csv_path: str, rows, current_row=None) -> None:
    directory = os.path.dirname(os.path.abspath(csv_path))
    os.makedirs(directory, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=MOVING_DATA_CSV_HEADERS)
        writer.writeheader()
        for row in rows or []:
            writer.writerow(row)
        if current_row is not None:
            writer.writerow(current_row)


def _is_finite(value) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _rounded_or_none(value, decimals: int):
    if not _is_finite(value):
        return None
    rounded = round(float(value), int(decimals))
    if rounded == -0.0:
        rounded = 0.0
    return rounded


def _json_array(values, decimals: int) -> str:
    rounded_values = [_rounded_or_none(value, decimals) for value in values]
    return json.dumps(rounded_values, separators=(",", ":"))


def _vehicle_relative_angle(env) -> float:
    if hasattr(env, "steering_offset"):
        return float(getattr(env, "steering_offset", 0.0))
    car_angle = float(getattr(env, "car_angle", 0.0))
    base_angle = float(getattr(env, "base_car_angle", 90.0))
    return car_angle - base_angle
