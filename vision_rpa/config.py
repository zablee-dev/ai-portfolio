from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
TEMPLATES_DIR = ROOT_DIR / "templates"
WORKFLOWS_DIR = ROOT_DIR / "workflows"
STATIC_DIR = ROOT_DIR / "web" / "static"
JOBS_DIR = ROOT_DIR / "jobs"
TRACES_DIR = ROOT_DIR / "traces"
LOG_FILE = ARTIFACTS_DIR / "vision_rpa.log"

for directory in [DATA_DIR, ARTIFACTS_DIR, TEMPLATES_DIR, WORKFLOWS_DIR, STATIC_DIR, JOBS_DIR, TRACES_DIR]:
    directory.mkdir(parents=True, exist_ok=True)
