"""Startup check of the MSK data root, and the initial settings when there is none.

ensure_msk_root shows the pages of init_pages one after another. Call it right after the
QApplication is made, before anything reads the store (the UI modules read
client_config.json as soon as they are imported):

    if not ensure_msk_root():
        return          # the user cancelled: do not start
"""
from __future__ import annotations

from shellarc_engine.config import msk_root
from shellarc_engine.config import root_profile
from shellarc_client.ui.init_ops.init_pages import (
    ExistingFilesPage, ProfilePage, RootPage
)
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver


def ensure_msk_root(force_set: bool = False) -> bool:
    """Use MSK_ROOT when it names an existing folder; otherwise run the initial settings.
    A root already set in this process (e.g. by a test) is kept as is.
    Returns False when the user cancelled."""
    if not force_set:
        if MSKUT_PathSolver.root is not None:
            return True
        usable = msk_root.usable_msk_root()
        if usable is not None:
            msk_root.apply_msk_root(usable)
            return True

    path = msk_root.env_msk_root() or str(msk_root.default_msk_root())
    while True:
        # page 1: choose the root
        root_page = RootPage(path)
        if not root_page.exec():
            return False
        path = root_page.path_text()
        root = str(MSKUT_PathSolver().root_dir)

        # page 2: files that are already there
        if root_profile.existing_items(root):
            files_page = ExistingFilesPage(root)
            if not files_page.exec():
                return False
            if files_page.choice == ExistingFilesPage.KEEP:
                return True
            if files_page.choice == ExistingFilesPage.OTHER:
                continue        # back to page 1

        # page 3: fill the empty root from a profile, or not
        return bool(ProfilePage(root).exec())
