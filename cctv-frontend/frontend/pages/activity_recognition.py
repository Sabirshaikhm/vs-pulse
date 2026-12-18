"""VisionPulse Activity Recognition."""
from frontend.features.vision import render_vision


def render() -> None:
    render_vision("Activity Recognition", "Pose and motion estimates for each person track.", "activities")
