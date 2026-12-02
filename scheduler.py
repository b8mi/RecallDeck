from datetime import date, timedelta


def sm2_update(quality, repetitions, interval_days, ease_factor):
    if quality not in (0, 1, 2, 3, 4, 5):
        raise ValueError("Quality must be between 0 and 5.")

    next_ease = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    next_ease = max(1.3, next_ease)

    if quality < 3:
        next_repetitions = 0
        next_interval = 1
    else:
        if repetitions == 0:
            next_interval = 1
        elif repetitions == 1:
            next_interval = 6
        else:
            next_interval = max(1, round(interval_days * next_ease))
        next_repetitions = repetitions + 1

    next_due = (date.today() + timedelta(days=next_interval)).isoformat()

    return {
        "repetitions": next_repetitions,
        "interval_days": next_interval,
        "ease_factor": round(next_ease, 3),
        "due_date": next_due,
        "lapses_increment": 1 if quality < 3 else 0,
    }


def rating_quality(rating):
    values = {
        "Again": 0,
        "Hard": 3,
        "Good": 4,
        "Easy": 5,
    }
    if rating not in values:
        raise ValueError("Unknown review rating.")
    return values[rating]
