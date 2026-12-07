"""Run the commands with the refund example: `python -m refund_example <command>`.

`demo` runs the demonstration; the other commands go to `run_command`.
"""

import os
import sys

from hitl_workflow.command_line import run_command
from hitl_workflow.settings import load_settings
from refund_example.demonstration import run_demonstration
from refund_example.use_case import build_use_case

if __name__ == "__main__":
    if sys.argv[1:] == ["demo"]:
        sys.exit(run_demonstration())
    sys.exit(run_command(sys.argv[1:], build_use_case(load_settings(os.environ))))
