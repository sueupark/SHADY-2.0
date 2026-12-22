import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shady.occupancy.grid import OccupancyGrid
from shady.occupancy.homography import ground_plane_from_mapping, load_ground_plane
from shady.occupancy.zones import coverage_report


def _rect_plane(**kwargs):
    base = dict(
        image_points=[(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)],
        world_points=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)],
        calibration_source="defined",
        cell_m=1.0,
        x_min=0.0,
        x_max=10.0,
        y_min=0.0,
        y_max=10.0,
        min_density=0.5,
        min_observations=3,
        reference_width=100,
        reference_height=100,
    )
    base.update(kwargs)
    return ground_plane_from_mapping(**base)


class HomographyTests(unittest.TestCase):
    def test_corners_and_center_map_to_the_world_rectangle(self) -> None:
        plane = _rect_plane()
        for (u, v), (x, y) in zip(plane.image_points, plane.world_points):
            got = plane.project(u, v)
            self.assertIsNotNone(got)
            self.assertAlmostEqual(got[0], x, places=3)
            self.assertAlmostEqual(got[1], y, places=3)
        center = plane.project(50, 50)
        self.assertAlmostEqual(center[0], 5.0, places=3)
        self.assertAlmostEqual(center[1], 5.0, places=3)

    def test_loader_scales_image_points_to_the_frame(self) -> None:
        path = Path(__file__).resolve().parents[1] / "config" / "ground_plane.example.yaml"
        plane = load_ground_plane(path, 640, 360)
        self.assertEqual(plane.calibration_source, "defined")
        self.assertAlmostEqual(plane.scale_x, 0.5)
        self.assertAlmostEqual(plane.scale_y, 0.5)
        self.assertAlmostEqual(plane.image_points[0][0], 120.0)
        self.assertAlmostEqual(plane.image_points[0][1], 350.0)


class GridTests(unittest.TestCase):
    def test_density_and_one_coverage_zone(self) -> None:
        plane = _rect_plane()
        grid = OccupancyGrid(plane)
        for _ in range(4):
            grid.add_frame([(5.0, 5.0, 3)])
        self.assertEqual(grid.cell_at(5.0, 5.0), (5, 5))
        self.assertAlmostEqual(grid.density(5, 5), 1.0)
        report = coverage_report(grid)
        self.assertEqual(len(report["zones"]), 1)
        zone = report["zones"][0]
        self.assertEqual(zone["track_ids"], [3])
        self.assertLessEqual(zone["x_min_m"], 5.0)
        self.assertGreater(zone["x_max_m"], 5.0)
        self.assertEqual(len(report["longitudinal_segments"]), 1)
        self.assertIsNone(report["actuator_command"])

    def test_sparse_hits_do_not_mark_coverage(self) -> None:
        plane = _rect_plane()
        grid = OccupancyGrid(plane)
        grid.add_frame([(5.0, 5.0, 1)])
        grid.add_frame([])
        grid.add_frame([])
        grid.add_frame([])
        self.assertEqual(coverage_report(grid)["zones"], [])

    def test_points_outside_the_rectangle_are_off_grid(self) -> None:
        grid = OccupancyGrid(_rect_plane())
        grid.add_frame([(11.0, 5.0, 1), (5.0, 5.0, 2)])
        self.assertEqual(grid.off_grid, 1)
        self.assertEqual(grid.observations[5][5], 1)


if __name__ == "__main__":
    unittest.main()
