from __future__ import annotations

from pathlib import Path

import yaml

from vision_rpa.workflow.models import WorkflowDefinition


def load_workflow(path: Path) -> WorkflowDefinition:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return WorkflowDefinition.model_validate(data)
