from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine, get_db
from .models import Earthquake
from .realtime import manager
from .schemas import EarthquakeOut, SyncResult
from .sync import sync_earthquakes

scheduler = AsyncIOScheduler(timezone="UTC")


async def scheduled_sync() -> None:
    db = SessionLocal()
    try:
        await sync_earthquakes(db, notify_new=manager.broadcast)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    scheduler.add_job(scheduled_sync, "interval", seconds=60, id="sync_usgs", replace_existing=True)
    scheduler.start()

    db = SessionLocal()
    try:
        await sync_earthquakes(db, notify_new=manager.broadcast, include_last_month_history=True)
    finally:
        db.close()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="Earthquake Realtime API", lifespan=lifespan)
static_dir = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(static_dir / "index.html")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/earthquakes", response_model=list[EarthquakeOut])
async def get_earthquakes(
    min_magnitude: float | None = Query(default=None, ge=-2, le=10),
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(default=2000, ge=1, le=20000),
    db: Session = Depends(get_db),
):
    query = db.query(Earthquake)

    if min_magnitude is not None:
        query = query.filter(Earthquake.magnitude >= min_magnitude)
    if start_time is not None:
        query = query.filter(Earthquake.time >= start_time)
    if end_time is not None:
        query = query.filter(Earthquake.time <= end_time)

    results = query.order_by(Earthquake.time.desc()).limit(limit).all()
    return results


@app.post("/api/sync", response_model=SyncResult)
async def trigger_sync(db: Session = Depends(get_db)):
    inserted, updated = await sync_earthquakes(
        db,
        notify_new=manager.broadcast,
        include_last_month_history=True,
    )
    return SyncResult(inserted=inserted, updated=updated)


@app.get("/api/earthquakes/latest", response_model=EarthquakeOut)
async def get_latest_quake(db: Session = Depends(get_db)):
    quake = db.query(Earthquake).order_by(Earthquake.time.desc()).first()
    if not quake:
        raise HTTPException(status_code=404, detail="No earthquake data")
    return quake


@app.websocket("/ws")
async def websocket_updates(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception:
        await manager.disconnect(websocket)


@app.get("/api/time")
async def server_time() -> dict[str, str]:
    return {"utc": datetime.now(timezone.utc).isoformat()}
