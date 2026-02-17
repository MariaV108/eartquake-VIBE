from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import httpx
from sqlalchemy.orm import Session

from .models import Earthquake

USGS_ALL_HOUR_FEED_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"
USGS_ALL_MONTH_FEED_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_month.geojson"


async def fetch_usgs_feed(feed_url: str) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(feed_url)
        response.raise_for_status()
        payload = response.json()
    return payload.get("features", [])


def _to_datetime(epoch_ms: int | float | None) -> datetime:
    if not epoch_ms:
        return datetime.now(timezone.utc)
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)


async def sync_earthquakes(
    db: Session,
    notify_new: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    include_last_month_history: bool = False,
) -> tuple[int, int]:
    feeds = [USGS_ALL_HOUR_FEED_URL]
    if include_last_month_history:
        feeds.insert(0, USGS_ALL_MONTH_FEED_URL)

    inserted = 0
    updated = 0
    quake_cache: dict[str, Earthquake] = {}

    for feed_url in feeds:
        features = await fetch_usgs_feed(feed_url)
        should_notify = notify_new is not None and feed_url == USGS_ALL_HOUR_FEED_URL

        for feature in features:
            event_id = feature.get("id")
            props = feature.get("properties", {})
            geom = feature.get("geometry", {})
            coords = geom.get("coordinates", [None, None, None])

            if not event_id or coords[0] is None or coords[1] is None:
                continue

            quake = quake_cache.get(event_id)
            if quake is None:
                quake = db.query(Earthquake).filter(Earthquake.event_id == event_id).first()

            is_new = quake is None
            if is_new:
                quake = Earthquake(event_id=event_id)
            quake_cache[event_id] = quake

            quake.place = props.get("place")
            quake.time = _to_datetime(props.get("time"))
            quake.magnitude = props.get("mag")
            quake.longitude = float(coords[0])
            quake.latitude = float(coords[1])
            quake.depth_km = float(coords[2]) if coords[2] is not None else None
            quake.source_url = props.get("url")

            if is_new:
                db.add(quake)
                inserted += 1
            else:
                updated += 1

            if is_new and should_notify:
                await notify_new(
                    {
                        "type": "earthquake.new",
                        "data": {
                            "event_id": quake.event_id,
                            "place": quake.place,
                            "time": quake.time.isoformat(),
                            "magnitude": quake.magnitude,
                            "longitude": quake.longitude,
                            "latitude": quake.latitude,
                            "depth_km": quake.depth_km,
                            "source_url": quake.source_url,
                        },
                    }
                )

    db.commit()
    return inserted, updated
