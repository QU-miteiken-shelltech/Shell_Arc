"""Startup check of the MSK data root, and the initial settings when there is none.

ensure_msk_root shows the pages of init_pages one after another. Call it right after the
QApplication is made, before anything reads the store (the UI modules read
client_config.json as soon as they are imported):

    if not ensure_msk_root():
        return          # the user cancelled: do not start
"""
from __future__ import annotations

from pathlib import Path

from shellarc_engine.config import msk_root
from shellarc_engine.config import root_profile
from shellarc_client.ui.init_ops.init_pages import (
    ExistingFilesPage, MountSettingPage, ProfilePage, 
    RootPage
)
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver


def ensure_msk_root(force_set: bool = False) -> bool:
    """Ensure a valid MSK data root is configured, running initial settings if needed.

    Uses ``MSK_ROOT`` when it names an existing folder; otherwise displays the
    initial settings pages in order. A root already set in this process (for
    example, by a test) is kept as is unless ``force_set`` is True.

    Args:
        force_set: Whether to run the initial settings wizard even if a root is
            already set or usable.

    Returns:
        True if a root was configured or already available; False if the user
        cancelled any setup page.
    """
    if not force_set:
        if MSKUT_PathSolver.root is not None:
            return True
        usable_root = msk_root.usable_msk_root()
        if usable_root is not None:
            msk_root.apply_msk_root(usable_root)
            return True

    initial_root_path = msk_root.env_msk_root() or str(msk_root.default_msk_root())
    while True:
        # page 1: choose the root
        root_page = RootPage(initial_root_path)
        root_page_result = root_page.exec()
        if not root_page_result:
            return False
        initial_root_path = root_page.path_edit.text().strip()
        msk_root_dir = str(MSKUT_PathSolver().root_dir)

        # page 2: set mount directory
        mount_setting_page = MountSettingPage(root=msk_root_dir)
        mount_setting_page_result = mount_setting_page.exec()
        if not mount_setting_page_result:
            return False
        mount_dir = mount_setting_page.mount_dir

        # page 3: files that are already there
        if root_profile.existing_items(msk_root_dir):
            existing_files_page = ExistingFilesPage(msk_root_dir)
            existing_files_page_result = existing_files_page.exec()
            if not existing_files_page_result:
                return False
            if existing_files_page.choice == ExistingFilesPage.KEEP:
                return True
            if existing_files_page.choice == ExistingFilesPage.OTHER:
                continue        

        # page 4: fill the empty root from a profile, or not
        if not Path(mount_dir).exists():
            Path(mount_dir).mkdir(parents=True)
        profile_page_result = ProfilePage(
            root=msk_root_dir,
            mount_dir=mount_dir
        ).exec()
        return bool(profile_page_result)
