from __future__ import annotations

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from vision_rpa.config import ARTIFACTS_DIR, ROOT_DIR, STATIC_DIR, WORKFLOWS_DIR
from vision_rpa.core.events import Event
from vision_rpa.data.pipeline import DataPipeline
from vision_rpa.dashboard.schemas import ManualRowsRequest, StartRequest
from vision_rpa.dashboard.stream import create_stream_response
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
    app = FastAPI(title="Vision RPA — AI Automation Platform")
    service = AutomationService()
    pipeline = DataPipeline()
    sockets = WebSocketManager()

    # CORS for Next.js frontend
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    async def on_event(event: Event) -> None:
        await sockets.broadcast(event.to_dict())

    @app.on_event("startup")
    async def startup() -> None:
        await service.event_bus.subscribe(on_event)

    # ── Static dashboard (fallback) ──────────────────────────────────────────

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return (STATIC_DIR / "index.html").read_text(encoding="utf-8")

    # ── Configuration endpoints ──────────────────────────────────────────────

    @app.get("/api/browsers")
    async def browsers() -> dict:
        return {"browsers": service.available_browsers()}

    @app.get("/api/workflows")
    async def workflows() -> dict:
        return {"workflows": [str(path.relative_to(ROOT_DIR)) for path in WORKFLOWS_DIR.glob("*.yaml")]}

    # ── Input endpoints ──────────────────────────────────────────────────────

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

    # ── Control endpoints ────────────────────────────────────────────────────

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

    # ── Output endpoints ─────────────────────────────────────────────────────

    @app.get("/api/output")
    async def output():
        csv_path = ARTIFACTS_DIR / "automation_output.csv"
        if not csv_path.exists():
            from fastapi.responses import JSONResponse
            return JSONResponse(
                {"error": "no_output", "message": "No output file yet — run an automation first."},
                status_code=404,
            )
        return FileResponse(csv_path, filename="automation_output.csv")

    # ── Metrics endpoint ─────────────────────────────────────────────────────

    @app.get("/api/metrics")
    async def metrics() -> dict:
        m = service.metrics
        return {
            "total_inputs": m.total_inputs,
            "completed_automations": m.completed_automations,
            "failed_steps": m.failed_steps,
            "current_step": m.current_step,
            "system_state": m.system_state,
            "success_rate": round(m.completed_automations / max(m.total_inputs, 1) * 100, 1),
            "retry_count": m.retry_count,
        }

    # ── Event history endpoint ───────────────────────────────────────────────

    @app.get("/api/events/history")
    async def events_history(limit: int = 100, event_type: str | None = None) -> dict:
        history = service.event_bus.get_history(limit=limit, event_type=event_type)
        return {"events": history, "total": len(history)}

    # ── Trace / Replay endpoints ─────────────────────────────────────────────

    @app.get("/api/traces")
    async def list_traces() -> dict:
        runs = service.tracer.list_runs()
        return {"runs": runs}

    @app.get("/api/traces/{run_id}")
    async def get_trace(run_id: str) -> dict:
        data = service.tracer.load_run(run_id)
        if data is None:
            return {"error": "not_found"}
        return data

    @app.get("/api/traces/{run_id}/frames/{filename}")
    async def get_trace_frame(run_id: str, filename: str) -> FileResponse:
        path = service.tracer.get_frame_path(run_id, filename)
        if path is None:
            from fastapi.responses import JSONResponse
            return JSONResponse({"error": "not_found"}, status_code=404)
        return FileResponse(path)

    # ── Live screen stream ───────────────────────────────────────────────────

    @app.get("/api/stream")
    async def screen_stream():
        return create_stream_response(service.streamer)

    # ── System info ──────────────────────────────────────────────────────────

    @app.get("/api/system")
    async def system_info() -> dict:
        return {
            "perception": {
                "template": True,
                "ai": service.perception.ai.is_available(),
                "ocr": service.perception.ocr.is_available(),
            },
            "self_healing": {
                "total_heals": service.perception.healer.total_heals,
            },
        }

    # ── WebSocket ────────────────────────────────────────────────────────────

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await sockets.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            sockets.disconnect(websocket)

    # ── Demo form ────────────────────────────────────────────────────────────

    @app.get("/demo/form", response_class=HTMLResponse)
    async def demo_form() -> str:
        return (STATIC_DIR / "demo_form.html").read_text(encoding="utf-8")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
