"""Sidewalk occupancy grid built from tracked foot points."""

from shady.occupancy.grid import OccupancyGrid
from shady.occupancy.homography import GroundPlane, load_ground_plane
from shady.occupancy.zones import coverage_report

__all__ = ["GroundPlane", "OccupancyGrid", "coverage_report", "load_ground_plane"]
