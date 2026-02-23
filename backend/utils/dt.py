import datetime


def str_iso_dt(str_datetime: str) -> datetime.datetime:
    # Z → UTC
    return datetime.datetime.fromisoformat(str_datetime.replace("Z", "+00:00"))

