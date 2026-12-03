"""Rule correctness on real data: `app.teams.checkin.detect_two_nights` against the evaluated rule
of eval/sick_alert_romani.py (from the median, HRV 25%, two nights in a row), on every night of
the 51 LifeSnaps people. Free, no model. Prints counts only.

Run from the repository root: `PYTHONPATH=backend:eval python eval/sick_alert_romani_app_check.py`.
"""

import pandas as pd
import real_data
from app.teams import checkin
from sick_alert_real import temperature_by_key
from sick_alert_romani import Night

CHOSEN = ("median", "25%")


def main() -> None:
    people = temperature_by_key(real_data.load_lifesnaps())
    agree = total = fired = 0
    for frame in people.values():
        night = Night(frame)
        one = night.abnormal(CHOSEN)
        for t in range(1, len(night.days)):
            day = night.days[t].date()
            row = night.frame.loc[night.days[t], list(checkin.NIGHT_SIGNALS)]
            if row.isna().all():
                continue  # no reading that night: the app looks at an earlier night instead
            expected = bool(night.eligible[t - 1] and night.eligible[t] and one[t - 1] and one[t])
            got = bool(checkin.detect_two_nights(night.frame.loc[: pd.Timestamp(day)], day))
            agree += expected == got
            fired += got
            total += 1
    print({"nights": total, "agree": agree, "app_fires": fired})
    assert agree == total


if __name__ == "__main__":
    main()
