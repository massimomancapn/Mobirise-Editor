#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#---------------------------------------------------------------------------
# \file setup_cx.py
# \brief cx_Freeze setup script for MobiEditor (Windows/Linux/macOS)
# \version 2.0
# \date 2025-08-07
# \author Massimo Manca - AIoTech
#---------------------------------------------------------------------------

import sys
from cx_Freeze import setup, Executable

# Configuration constants
APP_NAME = "MobiriseEditor"
VERSION = "2.0"
AUTHOR = "Massimo Manca"
EMAIL = "massimo.manca@aiotech.net"
MAIN_SCRIPT = "src/mobieditor.py"

def get_tcl_tk_paths():
    """Find Tcl/Tk runtime paths for bundling"""
    try:
        import tkinter
        import os

        root = tkinter.Tk()
        root.withdraw()  # niente finestra
        tcl_lib = root.tk.eval('info library')
        root.destroy()

        # di solito tk sta accanto a tcl, basta risalire di una cartella
        tk_lib = os.path.join(os.path.dirname(tcl_lib), "tk8.6")

        return tcl_lib, tk_lib

    except ImportError:
        return None, None

def get_platform_specific_resources():
    """Return platform-specific include files and icon path"""
    tcl_dir, tk_dir = get_tcl_tk_paths()
    include_files = []
    icon_path = None

    # Common resources
    locale_files = [
        ('locales/de/LC_MESSAGES/mobieditor.mo', 'locales/de/LC_MESSAGES/mobieditor.mo'),
        ('locales/en/LC_MESSAGES/mobieditor.mo', 'locales/en/LC_MESSAGES/mobieditor.mo'),
        ('locales/it/LC_MESSAGES/mobieditor.mo', 'locales/it/LC_MESSAGES/mobieditor.mo')
    ]

    if sys.platform == "win32":
        # Windows configuration
        icon_path = "res/icons/win/mobieditor.ico"
        include_files = locale_files + [
            ('res/icons/win/mobieditor.ico', 'mobieditor.ico'),
            ('res/icons/win/mobieditor.ico', 'lib/mobieditor.ico')
        ]
    elif sys.platform == "darwin":
        # macOS configuration
        icon_path = "res/icons/mac/mobieditor.icns"
        include_files = locale_files + [
            ('res/icons/mac/mobieditor.icns', 'mobieditor.icns')
        ]
        if tcl_dir and tk_dir:
            include_files.extend([
                (tcl_dir, 'lib/tcl8.6'),
                (tk_dir, 'lib/tk8.6')
            ])
    else:
        # Linux configuration
        icon_path = "res/icons/128x128/apps/mobieditor.png"
        include_files = locale_files + [
            ('res/icons/128x128/apps/mobieditor.png', 'mobieditor.png'),
            ('res/icons/128x128/apps/mobieditor.png', 'share/icons/hicolor/128x128/apps/mobieditor.png')
        ]
        if tcl_dir and tk_dir:
            include_files.extend([
                (tcl_dir, 'lib/tcl8.6'),
                (tk_dir, 'lib/tk8.6')
            ])

    return include_files, icon_path

def get_build_options():
    """Return platform-specific build options"""
    include_files, _ = get_platform_specific_resources()
    
    common_options = {
        "packages": ["os", "tkinter", "bs4", "pygments"],
        "excludes": ["test", "unittest"],
        "include_files": include_files,
        "optimize": 2
    }

    if sys.platform == "win32":
        common_options.update({
            "include_msvcr": True,
            "silent": True
        })
    
    return {"build_exe": common_options}

def create_executables():
    """Create platform-specific executables"""
    _, icon_path = get_platform_specific_resources()
    base = None
    target_name = APP_NAME.lower()
    target_name = "mobieditor"

    if sys.platform == "win32":
        base = "Win32GUI"
        target_name += ".exe"
    
    return [Executable(
        script=MAIN_SCRIPT,
        base=base,
        target_name=target_name,
        icon=icon_path,
        copyright=f"Copyright © 2022-2025 {AUTHOR}",
        shortcut_name=APP_NAME,
        shortcut_dir="DesktopFolder"
    )]

if __name__ == "__main__":
    setup(
        name=APP_NAME,
        version=VERSION,
        description="Editor for Mobirise project files",
        author=AUTHOR,
        author_email=EMAIL,
        options=get_build_options(),
        executables=create_executables()
    )