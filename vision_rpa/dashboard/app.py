from __future__ import annotations

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from vision_rpa.config import ARTIFACTS_DIR, ROOT_DIR, STATIC_DIR, WORKFLOWS_DIR
from vision_rpa.core.events import Event
from vision_rpa.data.pipeline import DataPipeline
from vision_rpa.dashboard.schemas import ManualRowsRequest, StartRequest
from vision_rpa.service import AutomationService


class WebSocketManager:
    def __init__(self) -> None:
        self.connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.connections.discard(websocket)

    async def broadcast(self, payload: dict) -> None:
        stale: list[WebSocket] = []
        for connection in self.connections:
            try:
                await connection.send_json(payload)
            except Exception:
                stale.append(connection)
        for connection in stale:
            self.disconnect(connection)


def create_app() -> FastAPI:
    app = FastAPI(title="Vision RPA Dashboard")
    service = AutomationService()
    pipeline = DataPipeline()
    sockets = WebSocketManager()

    async def on_event(event: Event) -> None:
        await sockets.broadcast({"type": event.event_type, "payload": event.payload, "ts": event.ts})

    @app.on_event("startup")
    async def startup() -> None:
        await service.event_bus.subscribe(on_event)

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return (STATIC_DIR / "index.html").read_text(encoding="utf-8")

    @app.get("/api/browsers")
    async def browsers() -> dict:
        return {"browsers": service.available_browsers()}

    @app.get("/api/workflows")
    async def workflows() -> dict:
        return {"workflows": [str(path.relative_to(ROOT_DIR)) for path in WORKFLOWS_DIR.glob("*.yaml")]}

    @app.post("/api/input/manual")
    async def input_manual(payload: ManualRowsRequest) -> dict:
        service.rows = pipeline.merge_form_rows([row.model_dump() for row in payload.rows])
        return {"rows": len(service.rows)}

    @app.post("/api/input/csv")
    async def input_csv(file: UploadFile = File(...)) -> dict:
        contents = await file.read()
        upload_path = ARTIFACTS_DIR / f"upload_{file.filename}"
        upload_path.write_bytes(contents)
        service.rows = pipeline.load_csv(upload_path)
        return {"rows": len(service.rows)}

    @app.post("/api/start")
    async def start(payload: StartRequest) -> dict:
        await service.start(ROOT_DIR / payload.workflow_path, service.rows, payload.browser)
        return {"status": "started"}

    @app.post("/api/pause")
    async def pause() -> dict:
        await service.pause()
        return {"status": "paused"}

    @app.post("/api/resume")
    async def resume() -> dict:
        await service.resume()
        return {"status": "resumed"}

    @app.post("/api/manual-override")
    async def manual_override() -> dict:
        await service.resume()
        return {"status": "confirmed"}

    @app.get("/api/output")
    async def output() -> FileResponse:
        return FileResponse(ARTIFACTS_DIR / "automation_output.csv")

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await sockets.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            sockets.disconnect(websocket)

    @app.get("/demo/form", response_class=HTMLResponse)
    async def demo_form() -> str:
        return (STATIC_DIR / "demo_form.html").read_text(encoding="utf-8")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
