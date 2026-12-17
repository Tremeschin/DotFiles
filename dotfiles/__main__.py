import sys
from pathlib import Path

from parsenaut.cyclopts import Launcher

from dotfiles.stow import Stow


def main():
    launcher = Launcher(keyword="System")

    # Temporary
    stow = Stow()
    stow.sources.append(Path(__file__).parent.joinpath("stow", "common"))
    launcher.cli.command(stow.sync)

    launcher.cli(sys.argv[1:])
