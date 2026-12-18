"""VisionPulse Object Monitoring."""
from frontend.features.vision import render_vision


def render() -> None:
    render_vision("Object Monitoring", "Object classes, track IDs and movement paths.", "objects")
