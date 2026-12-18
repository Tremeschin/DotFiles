from platformdirs import PlatformDirs

__about__   = "System dotfiles and management"
__package__ = "dotfiles"
__version__ = "1.0"
__license__ = "MIT"

dirs = PlatformDirs(
    appname=__package__,
    opinion=True,
)
