import sys
from pathlib import Path

from parsenaut.cyclopts import Launcher


def main() -> None:
    launcher = Launcher(keyword="System")
    launcher.smart(
        package=Path(__file__).parent,
        directories=["machine"]
    )
    launcher.cli(sys.argv[1:])
