from enum import StrEnum

class SubscriptionPeriod(StrEnum):
    MONTH_1 = "MONTH_1"
    MONTH_3 = "MONTH_3"
    MONTH_6 = "MONTH_6"

    WEEKS_1 = "WEEKS_1"
    WEEKS_2 = "WEEKS_2"
    WEEKS_3 = "WEEKS_3"

    DAYS_1  = "DAYS_1"
    DAYS_2  = "DAYS_2"
    DAYS_3  = "DAYS_3"

    @classmethod
    def _missing_(cls, value):
        if not isinstance(value, str):
            return None
        aliases = {
            "monthly":     cls.MONTH_1,
            "quarterly":   cls.MONTH_3,
            "semiannual":  cls.MONTH_6,
        }
        return aliases.get(value)

    @property
    def days(self) -> int:
        unit, _, num = self.name.partition("_")
        n = int(num)
        return {"MONTH": 30, "WEEKS": 7, "DAYS": 1}[unit] * n
    @property
    def days(self) -> int:
        config = {
            "MONTH_6": ("MONTH", 6),
            "MONTH_3": ("MONTH", 3),
            "MONTH_1": ("MONTH", 1),
            "WEEKS_3": ("WEEKS", 3),
            "WEEKS_2": ("WEEKS", 2),
            "WEEKS_1": ("WEEKS", 1),
            "DAYS_3": ("DAYS", 3),
            "DAYS_2": ("DAYS", 2),
            "DAYS_1": ("DAYS", 1),
        }

        unit, value = config[self.name]  # Используем self.name вместо self.value
        if unit == "MONTH":
            return value * 30
        elif unit == "WEEKS":
            return value * 7
        else:  # DAYS
            return value
