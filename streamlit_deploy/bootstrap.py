from __future__ import annotations

import sys
from pathlib import Path

from streamlit_deploy.runtime_env import init_streamlit_deploy_env


def bootstrap_pythonpath() -> None:
    current = Path(__file__).resolve()
    project_root = current.parents[1]

    for p in [project_root]:
        p_str = str(p)
        if p_str not in sys.path:
            sys.path.insert(0, p_str)

    init_streamlit_deploy_env()