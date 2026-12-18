from abc import abstractmethod
from collections.abc import Iterable
from pathlib import Path
from typing import override

from attrs import Factory, define

# ---------------------------------------------------------------------------- #

@define
class Action:
    source: Path
    symlink: Path

    @abstractmethod
    def apply(self) -> None:
        ...

@define
class Pass(Action):
    """Symlink is accurate"""

@define
class Skip(Action):
    """Overriden source priority"""

@define
class Remove(Action):
    """Points elsewhere, broken, or not seen anymore"""

    target: Path
    """Sync root"""

    @override
    def apply(self) -> None:
        self.symlink.unlink(missing_ok=True)

        # Clear empty directories up to target
        for parent in self.symlink.parents:
            if parent == self.target:
                break
            if not parent.is_dir():
                continue
            if not any(parent.iterdir()):
                parent.rmdir()

@define
class Link(Action):
    """Create missing symlink"""

    @override
    def apply(self) -> None:
        self.symlink.parent.mkdir(parents=True, exist_ok=True)
        self.symlink.unlink(missing_ok=True)
        self.symlink.symlink_to(self.source)

@define
class Convert(Action):
    """Equal content but not a symlink"""

    @override
    def apply(self) -> None:
        self.symlink.unlink()
        self.symlink.symlink_to(self.source)

# ---------------------------------------------------------------------------- #

@define
class Stow:
    """
    Symlink and sync source dotfiles into a target tree:
    - Prioritizes the first relative file in sources
    - Automatic conversion if contents are the same
    - Intentionally doesn't support adoption
    """

    target: Path = Factory(Path.home)
    """Root directory to sync sources into"""

    sources: list[Path] = Factory(list)
    """Ordered directories to sync"""

    @staticmethod
    def get(source: str) -> Path:
        """Get a sources path in stow package"""
        return Path(__file__).parent.joinpath(source)

    @property
    def tracker(self) -> Path:
        """Symlinked known files tracker"""
        return self.target.joinpath(".stow")

    files: list[Path] = Factory(list)
    """Absolute paths of tracked symlinks"""

    def __attrs_post_init__(self) -> None:
        if self.tracker.is_file():
            for item in self.tracker.read_text().splitlines():
                self.files.append(self.target.joinpath(item))

    @staticmethod
    def local(path: Path) -> bool:
        """Stable path fragments expected resolving to source"""
        return path.exists() and (set(path.resolve().parts) >= {".dotfiles", "dotfiles", "stow"})

    def plan(self) -> Iterable[Action]:
        """Get actions list for syncing"""

        # Safety checks
        if not all(x.is_dir() for x in self.sources):
            raise RuntimeError(f"Not directory sources {self.sources}")
        if any(self.target.is_relative_to(x) for x in self.sources):
            raise RuntimeError("Cannot sync to a path inside sources")

        # Remove bad tracked links.
        for symlink in self.files.copy():
            if not symlink.is_symlink():
                continue
            if self.local(symlink):
                continue
            yield Remove(
                source=symlink.readlink(),
                symlink=symlink,
                target=self.target,
            )

        # Priority visited dotfiles
        seen: set[Path] = set()

        for root in self.sources:
            for source in root.rglob("*"):
                if source.is_dir():
                    continue

                relative = source.relative_to(root)
                symlink = self.target.joinpath(relative)

                # First seen priority
                if relative in seen:
                    yield Skip(source=source, symlink=symlink)
                    continue

                seen.add(relative)

                # Accurate symlink
                if symlink.resolve() == source.resolve():
                    yield Pass(source=source, symlink=symlink)
                    continue

                # Replace existing symlink
                if symlink.is_symlink():
                    yield Link(source=source, symlink=symlink)
                    continue

                # Automatically adopt on content match
                if symlink.exists():
                    if not symlink.is_file():
                        raise RuntimeError(f"Not a file for conversion {symlink}")
                    if symlink.read_bytes() != source.read_bytes():
                        raise RuntimeError(f"Detached file • adopt it {symlink}")

                    yield Convert(source=source, symlink=symlink)
                    continue

                yield Link(source=source, symlink=symlink)

        # Clean dangling files on tracker
        for symlink in self.files.copy():
            if not symlink.is_symlink():
                continue
            if symlink.relative_to(self.target) in seen:
                continue
            yield Remove(
                source=symlink.readlink(),
                symlink=symlink,
                target=self.target,
            )

    def sync(self, dry: bool = False) -> None:
        """Plan and execute the source synchronization."""

        for action in self.plan():
            print(action)

            if not dry:
                action.apply()

            if isinstance(action, Skip):
                continue
            if isinstance(action, Remove):
                self.files.remove(action.symlink)
                continue
            if action.symlink not in self.files:
                self.files.append(action.symlink)

        # Update tracking manifest
        if not dry:
            self.files.sort()
            self.tracker.parent.mkdir(parents=True, exist_ok=True)

            with self.tracker.open("w") as file:
                for symlink in self.files:
                    file.write(f"{symlink.relative_to(self.target)}\n")
