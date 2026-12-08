"""Unit test EduParking - Phần A: REQ-01..05 (hàm thuần), Phần B: REQ-06..12 (ParkingLot)."""
from datetime import datetime, timedelta

import pytest

from parking_app import (ParkingLot, is_valid_plate, occupancy_rate,
                         parked_hours, parking_fee)

IN = datetime(2026, 3, 1, 8, 0)          # giờ vào chuẩn: 01/03/2026 08:00


def after(minutes):
    """Giờ ra = giờ vào + số phút."""
    return IN + timedelta(minutes=minutes)


# =====================  PHẦN A: HÀM THUẦN  =====================
class TestReq01Plate:
    def test_positive_valid_plate(self):
        assert is_valid_plate("59A-12345")

    @pytest.mark.parametrize("plate", [
        "", "5A-12345", "59a-12345", "59A12345", "59A-1234", "59A-123456", "595-12345", "59AB-12345"])
    def test_negative_wrong_format_is_invalid(self, plate):
        assert not is_valid_plate(plate)

    @pytest.mark.parametrize("plate", ["00A-00000", "99Z-99999"])
    def test_edge_smallest_and_largest_plate(self, plate):
        assert is_valid_plate(plate)


class TestReq02ParkedHours:
    @pytest.mark.parametrize("minutes, expected", [(30, 1), (90, 2), (150, 3)])
    def test_positive_round_up_to_hour(self, minutes, expected):
        assert parked_hours(IN, after(minutes)) == expected

    def test_negative_out_before_in_raises(self):
        with pytest.raises(ValueError, match="INVALID_TIME"):
            parked_hours(IN, after(-1))

    @pytest.mark.parametrize("minutes, expected", [
        (0, 1), (1, 1), (59, 1), (60, 1), (61, 2), (120, 2), (121, 3)])
    def test_edge_hour_boundaries(self, minutes, expected):
        assert parked_hours(IN, after(minutes)) == expected


class TestReq03MotorbikeFee:
    @pytest.mark.parametrize("hours, expected", [(1, 5_000), (10, 17_000)])
    def test_positive_fee_in_each_tier(self, hours, expected):
        assert parking_fee("MOTORBIKE", hours) == expected

    @pytest.mark.parametrize("hours", [0, -1])
    def test_negative_hours_below_1_raises(self, hours):
        with pytest.raises(ValueError, match="INVALID_HOURS"):
            parking_fee("MOTORBIKE", hours)

    @pytest.mark.parametrize("hours, expected", [
        (1, 5_000), (4, 5_000), (5, 7_000), (16, 29_000), (17, 30_000), (18, 30_000)])
    def test_edge_tier_and_cap_boundaries(self, hours, expected):
        assert parking_fee("MOTORBIKE", hours) == expected


class TestReq04CarFee:
    @pytest.mark.parametrize("hours, expected", [(1, 20_000), (2, 20_000), (3, 30_000)])
    def test_positive_fee_1_2_3_hours(self, hours, expected):
        assert parking_fee("CAR", hours) == expected

    @pytest.mark.parametrize("vehicle", ["TRUCK", "car", ""])
    def test_negative_unknown_vehicle_raises(self, vehicle):
        with pytest.raises(ValueError, match="INVALID_VEHICLE"):
            parking_fee(vehicle, 1)

    def test_negative_check_in_unknown_vehicle_raises(self):
        lot = ParkingLot(5)
        with pytest.raises(ValueError, match="INVALID_VEHICLE"):
            lot.check_in("59A-12345", "TRUCK", IN)

    @pytest.mark.parametrize("hours, expected", [
        (19, 190_000), (20, 200_000), (21, 200_000), (100, 200_000)])
    def test_edge_cap_boundaries(self, hours, expected):
        assert parking_fee("CAR", hours) == expected


class TestReq05Occupancy:
    def test_positive_one_third_is_float(self):
        assert occupancy_rate(1, 3) == pytest.approx(33.3333, abs=1e-4)

    @pytest.mark.parametrize("capacity", [0, -5])
    def test_negative_capacity_not_positive_raises(self, capacity):
        with pytest.raises(ValueError, match="INVALID_CAPACITY"):
            occupancy_rate(1, capacity)

    @pytest.mark.parametrize("occupied, capacity, expected", [
        (0, 10, 0), (10, 10, 100), (1, 1, 100)])
    def test_edge_empty_and_full(self, occupied, capacity, expected):
        assert occupancy_rate(occupied, capacity) == expected


# =====================  PHẦN B: LỚP CÓ STATE  =====================
class LotCase:
    """Setup chạy trước MỖI test: bãi mới sức chứa 3, trống."""

    def setup_method(self):
        self.lot = ParkingLot(3)


class TestReq06CanEnter(LotCase):
    def test_positive_valid_plate_can_enter(self):
        assert self.lot.can_enter("59A-12345") is True

    def test_negative_blacklisted_plate_cannot_enter(self):
        self.lot.blacklist.add("59A-12345")
        assert self.lot.can_enter("59A-12345") is False

    def test_negative_invalid_plate_cannot_enter(self):
        assert self.lot.can_enter("59a-12345") is False

    @pytest.mark.parametrize("debt, expected", [
        (0, True), (99_999, True), (100_000, False), (100_001, False)])
    def test_edge_debt_around_100000(self, debt, expected):
        self.lot.debts["59A-12345"] = debt
        assert self.lot.can_enter("59A-12345") is expected

    @pytest.mark.parametrize("plate, debt, blacklisted", [
        ("59a-12345", 0, False), ("59A-12345", 0, True), ("59A-12345", 100_000, False)])
    def test_negative_check_in_not_allowed(self, plate, debt, blacklisted):
        self.lot.debts["59A-12345"] = debt
        if blacklisted:
            self.lot.blacklist.add("59A-12345")
        with pytest.raises(ValueError, match="NOT_ALLOWED"):
            self.lot.check_in(plate, "CAR", IN)

    def test_edge_not_allowed_checked_before_vehicle(self):
        self.lot.blacklist.add("59A-12345")
        with pytest.raises(ValueError, match="NOT_ALLOWED"):
            self.lot.check_in("59A-12345", "TRUCK", IN)


class TestReq07CheckInSuccess(LotCase):
    def test_positive_vehicle_is_recorded(self):
        self.lot.check_in("59A-12345", "CAR", IN)
        assert self.lot.inside == {"59A-12345": ("CAR", IN)}

    def test_positive_occupied_increases_by_one(self):
        self.lot.check_in("59A-12345", "CAR", IN)
        assert self.lot.occupied == 1

    def test_positive_motorbike_can_check_in(self):
        self.lot.check_in("59B-11111", "MOTORBIKE", IN)
        assert "59B-11111" in self.lot.inside

    def test_edge_debt_just_below_limit_can_check_in(self):
        self.lot.debts["59A-12345"] = 99_999
        self.lot.check_in("59A-12345", "CAR", IN)
        assert self.lot.occupied == 1


class TestReq08LotFull(LotCase):
    def setup_method(self):
        super().setup_method()
        self.lot = ParkingLot(1)
        self.lot.check_in("59A-11111", "CAR", IN)      # bãi sức chứa 1, đã đầy

    def test_negative_full_lot_raises(self):
        with pytest.raises(ValueError, match="LOT_FULL"):
            self.lot.check_in("59A-22222", "CAR", IN)

    def test_negative_full_lot_keeps_state(self):
        with pytest.raises(ValueError):
            self.lot.check_in("59A-22222", "CAR", IN)
        assert self.lot.occupied == 1
        assert list(self.lot.inside) == ["59A-11111"]

    def test_edge_last_free_slot_can_be_used(self):
        lot = ParkingLot(2)
        lot.check_in("59A-11111", "CAR", IN)
        lot.check_in("59A-22222", "CAR", IN)
        assert lot.occupied == 2

    def test_edge_vehicle_checked_before_full(self):
        with pytest.raises(ValueError, match="INVALID_VEHICLE"):
            self.lot.check_in("59A-22222", "TRUCK", IN)


class TestReq09AlreadyInside(LotCase):
    def setup_method(self):
        super().setup_method()
        self.lot.check_in("59A-12345", "CAR", IN)

    def test_negative_check_in_again_raises(self):
        with pytest.raises(ValueError, match="ALREADY_INSIDE"):
            self.lot.check_in("59A-12345", "CAR", IN)

    def test_negative_check_in_again_keeps_occupied(self):
        with pytest.raises(ValueError):
            self.lot.check_in("59A-12345", "CAR", IN)
        assert self.lot.occupied == 1

    def test_edge_full_checked_before_already_inside(self):
        lot = ParkingLot(1)
        lot.check_in("59A-12345", "CAR", IN)
        with pytest.raises(ValueError, match="LOT_FULL"):
            lot.check_in("59A-12345", "CAR", IN)


class TestReq10CheckOut(LotCase):
    def setup_method(self):
        super().setup_method()
        self.lot.check_in("59A-11111", "CAR", IN)
        self.lot.check_in("59B-22222", "MOTORBIKE", IN)

    def test_positive_returns_fee(self):
        assert self.lot.check_out("59A-11111", after(150)) == 30_000

    def test_positive_occupied_decreases_and_vehicle_removed(self):
        self.lot.check_out("59A-11111", after(60))
        assert self.lot.occupied == 1
        assert "59A-11111" not in self.lot.inside

    def test_positive_revenue_after_one_check_out(self):
        self.lot.check_out("59A-11111", after(60))
        assert self.lot.revenue == 20_000

    def test_edge_revenue_accumulates(self):
        self.lot.check_out("59A-11111", after(60))      # 20.000
        self.lot.check_out("59B-22222", after(60))      # 5.000
        assert self.lot.revenue == 25_000

    def test_edge_check_out_same_time_as_check_in(self):
        assert self.lot.check_out("59B-22222", IN) == 5_000


class TestReq11NotInside(LotCase):
    def test_negative_unknown_plate_raises(self):
        with pytest.raises(ValueError, match="NOT_INSIDE"):
            self.lot.check_out("59A-12345", after(60))

    def test_negative_second_check_out_raises(self):
        self.lot.check_in("59A-12345", "CAR", IN)
        self.lot.check_out("59A-12345", after(60))
        with pytest.raises(ValueError, match="NOT_INSIDE"):
            self.lot.check_out("59A-12345", after(60))

    def test_edge_rejected_check_out_keeps_state(self):
        with pytest.raises(ValueError):
            self.lot.check_out("59A-12345", after(60))
        assert self.lot.occupied == 0
        assert self.lot.revenue == 0


class TestReq12LostTicket(LotCase):
    def setup_method(self):
        super().setup_method()
        self.lot.check_in("59A-12345", "CAR", IN)

    def test_positive_lost_ticket_adds_surcharge_to_fee(self):
        assert self.lot.check_out("59A-12345", after(60), lost_ticket=True) == 70_000

    def test_positive_lost_ticket_adds_surcharge_to_revenue(self):
        self.lot.check_out("59A-12345", after(60), lost_ticket=True)
        assert self.lot.revenue == 70_000

    def test_edge_no_lost_ticket_has_no_surcharge(self):
        fee = self.lot.check_out("59A-12345", after(60), lost_ticket=False)
        assert fee == 20_000
        assert self.lot.revenue == 20_000

    def test_edge_surcharge_added_after_cap(self):
        lot = ParkingLot(1)
        lot.check_in("59B-11111", "MOTORBIKE", IN)
        assert lot.check_out("59B-11111", after(17 * 60), lost_ticket=True) == 80_000
