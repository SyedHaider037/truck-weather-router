import pytest

from trips.geo import sample_every
from trips.weather import MAX_POINTS, cell_of, corridor_cells

DALLAS, HOUSTON = (32.7767, -96.7970), (29.7604, -95.3698)
NEW_YORK, LOS_ANGELES = (40.7128, -74.0060), (34.0522, -118.2437)


@pytest.mark.parametrize("point, step, cell", [
    ((32.7767, -96.7970), 0.1, (32.8, -96.8)),
    ((32.74, -96.74), 0.1, (32.7, -96.7)),
    ((32.76, -96.76), 0.1, (32.8, -96.8)),  # negative longitudes round to the nearest centre too
    ((32.6, -96.6), 0.25, (32.5, -96.5)),
    ((32.7767, -96.7970), 1.0, (33.0, -97.0)),
])
def test_cell_of(point, step, cell):
    assert cell_of(point, step) == pytest.approx(cell)


def test_a_medium_trip_uses_the_finest_grid_and_covers_every_route_point():
    lines = [[DALLAS, HOUSTON], [DALLAS, (31.5, -97.0), HOUSTON]]
    step, cells = corridor_cells(lines, [])
    assert step == 0.1 and len(cells) <= MAX_POINTS
    for line in lines:
        assert all(cell_of(p, step) in cells for p in sample_every(line, 1.0))


def test_the_step_grows_until_the_count_fits_the_cap():
    lines = [[NEW_YORK, LOS_ANGELES], [NEW_YORK, (43.0, -96.0), LOS_ANGELES], [NEW_YORK, (33.0, -95.0), LOS_ANGELES]]
    step, cells = corridor_cells(lines, [])
    assert step > 0.1 and len(cells) <= MAX_POINTS
    assert all(cell_of(p, step) in cells for line in lines for p in sample_every(line, 1.0))


def test_checkpoints_always_have_their_cell():
    off_line = (31.0, -90.0)
    step, cells = corridor_cells([[DALLAS, HOUSTON]], [off_line])
    assert cell_of(off_line, step) in cells


def test_shared_points_are_one_cell():
    _, cells = corridor_cells([[DALLAS, HOUSTON], [DALLAS, HOUSTON]], [DALLAS])
    assert len(cells) == len(set(cells))
