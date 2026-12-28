"""PaperDesk uses QJSEngine only; no QML documents or visual QML plugins.

The standard hook also collects every installed QtQuick designer/control asset.
Those are unused here and include names that exceed ordinary Windows extraction
paths. Keep the binding's actual DLL dependencies without those optional files.
"""
from PyInstaller.utils.hooks.qt import add_qt6_dependencies

hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
