from typing import Optional

from gehomesdk import CooktopStatus

from .ge_erd_binary_sensor import GeErdBinarySensor


class GeCooktopStatusBinarySensor(GeErdBinarySensor):
    """Binary sensor that reports if any cooktop burner is active."""

    @property
    def is_on(self) -> Optional[bool]:
        """Return True when any burner that exists is reported as on."""
        try:
            status = self.appliance.get_erd_value(self.erd_code)
        except KeyError:
            return None

        if status is None:
            return None

        if not isinstance(status, CooktopStatus):
            return self._boolify(status)

        burners = status.burners or {}

        for burner in burners.values():
            exists = getattr(burner, "exists", False)
            is_on = self._boolify(getattr(burner, "on", None))
            if exists and is_on:
                return True

        if status.boolify():
            return True

        # Some appliances (e.g. slide-in ranges) don't report individual burner
        # state — all per-burner bytes stay 0x01/OFF. The EXT format's first byte
        # (vals[0]) is an aggregate "any burner active" flag that does change.
        # Check it directly via raw_value so we don't need to modify gehomesdk.
        raw = getattr(status, "raw_value", None)
        if raw and len(raw) >= 2:
            try:
                return int(raw[0:2], 16) != 0
            except (ValueError, TypeError):
                pass

        return False
