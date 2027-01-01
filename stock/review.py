"""What the household used up in a year, and how long it had been there."""

from .models import Item, Unit, Withdrawal, plain

TOP = 10
LONGEST = 5


def years(today):
    found = Withdrawal.objects.filter(undone=False).values_list("taken_on__year", flat=True)
    return sorted({*found.distinct(), today.year}, reverse=True)


def ranking(entries, key):
    first = sorted(entries.items(), key=lambda pair: (-pair[1][key], pair[0]))[:TOP]
    return [
        {
            "name": entry["name"],
            "times": entry["times"],
            "amounts": [(plain(quantity), unit) for unit, quantity in entry["amounts"].items()],
        }
        for _name, entry in first
    ]


def review(year, today, area=None):
    taken = Withdrawal.objects.filter(undone=False, taken_on__year=year).select_related("item")
    waiting = Item.objects.in_stock().exclude(age=Item.Age.UNKNOWN).select_related("area")
    if area:
        taken, waiting = taken.filter(item__area=area), waiting.filter(area=area)
    used, thrown, stays = {}, {}, []
    for withdrawal in taken.order_by("pk"):
        item, unit = withdrawal.item, Unit(withdrawal.unit)
        kind = thrown if withdrawal.wasted else used
        entry = kind.setdefault(
            item.name.casefold(), {"name": item.name, "amounts": {}, "weight": 0, "times": 0}
        )
        entry["amounts"][unit] = entry["amounts"].get(unit, 0) + withdrawal.quantity
        # To compare them, a weighed amount counts as one.
        entry["weight"] += 1 if unit.is_measured else withdrawal.quantity
        entry["times"] += 1
        if item.age != Item.Age.UNKNOWN:
            stays.append(
                {
                    "name": item.name,
                    "days": max(0, (withdrawal.taken_on - item.stored_on).days),
                    "taken_on": withdrawal.taken_on,
                    "estimated": item.age == Item.Age.ESTIMATED,
                }
            )
    longest = {}
    for stay in sorted(stays, key=lambda stay: -stay["days"]):
        longest.setdefault(stay["name"].casefold(), stay)
    return {
        "times": len(taken),
        "products": len({*used, *thrown}),
        "wasted": sum(entry["times"] for entry in thrown.values()),
        "average": round(sum(stay["days"] for stay in stays) / len(stays)) if stays else None,
        "estimated": any(stay["estimated"] for stay in stays),
        "top": ranking(used, "weight"),
        "thrown": ranking(thrown, "times"),
        "longest": list(longest.values())[:LONGEST],
        "waiting": waiting.order_by("stored_on", "pk")[:LONGEST] if year == today.year else [],
    }
