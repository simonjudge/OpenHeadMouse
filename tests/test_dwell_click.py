import pytest

from dwell_click.engine import DwellEngine, DwellSettings


def test_defaults_match_user_facing_defaults():
    settings = DwellSettings()
    assert settings.dwell_time_s == 1.0
    assert settings.movement_tolerance_px == 10.0
    assert settings.resume_time_s == 0.5
    assert settings.ring_color == "#ff0000"


def test_clicks_after_pointer_dwells_within_tolerance():
    engine = DwellEngine(DwellSettings(dwell_time_s=1.0, movement_tolerance_px=10.0))

    assert engine.update((100, 100), 0.0).progress == 0.0
    halfway = engine.update((106, 106), 0.5)
    assert halfway.progress == pytest.approx(0.5)
    completed = engine.update((103, 99), 1.0)
    assert completed.click is True
    assert completed.progress == 1.0


def test_moving_outside_tolerance_starts_a_new_dwell_area():
    engine = DwellEngine(DwellSettings(dwell_time_s=1.0, movement_tolerance_px=10.0))

    engine.update((0, 0), 0.0)
    engine.update((0, 0), 0.4)
    moved = engine.update((11, 0), 0.5)
    assert moved.progress == 0.0
    assert engine.update((11, 0), 1.0).progress == pytest.approx(0.5)


def test_returning_during_resume_window_continues_previous_progress():
    engine = DwellEngine(
        DwellSettings(dwell_time_s=1.0, movement_tolerance_px=10.0, resume_time_s=0.5)
    )

    engine.update((0, 0), 0.0)
    engine.update((0, 0), 0.4)
    engine.update((20, 0), 0.5)
    resumed = engine.update((2, 0), 0.8)
    assert resumed.progress == pytest.approx(0.4)
    assert engine.update((2, 0), 1.4).click is True


def test_returning_after_resume_window_does_not_restore_progress():
    engine = DwellEngine(
        DwellSettings(dwell_time_s=1.0, movement_tolerance_px=10.0, resume_time_s=0.2)
    )

    engine.update((0, 0), 0.0)
    engine.update((0, 0), 0.4)
    engine.update((20, 0), 0.5)
    returned = engine.update((0, 0), 0.8)
    assert returned.progress == 0.0


def test_stationary_pointer_only_clicks_once_until_it_moves_away():
    engine = DwellEngine(DwellSettings(dwell_time_s=1.0, movement_tolerance_px=10.0))

    engine.update((0, 0), 0.0)
    assert engine.update((0, 0), 1.0).click is True
    assert engine.update((0, 0), 2.0).click is False
    assert engine.update((20, 0), 2.1).visible is True
    assert engine.update((20, 0), 3.1).click is True


@pytest.mark.parametrize(
    "kwargs",
    [
        {"dwell_time_s": 0},
        {"movement_tolerance_px": -1},
        {"resume_time_s": -1},
        {"ring_diameter_px": 0},
        {"ring_thickness_px": 0},
        {"snap_radius_px": 7},
        {"snap_radius_px": 501},
        {"snap_radius_px": 48.5},
        {"snap_backend": "other"},
        {"zoom_width_px": 0},
        {"zoom_height_px": -1},
        {"zoom_width_px": 2.5},
        {"zoom_scale": 1},
        {"zoom_scale": float("nan")},
        {"zoom_scale": float("inf")},
    ],
)
def test_invalid_settings_are_rejected(kwargs):
    with pytest.raises(ValueError):
        DwellSettings(**kwargs)


def test_qt_service_clicks_injected_mouse_controller(qt_app):
    from dwell_click.service import DwellClickService

    class Mouse:
        def __init__(self):
            self.clicks = []

        def click(self, button):
            self.clicks.append(button)

    now = [0.0]
    mouse = Mouse()
    service = DwellClickService(
        DwellSettings(dwell_time_s=1.0),
        mouse_controller=mouse,
        position_provider=lambda: (100.0, 100.0),
        clock=lambda: now[0],
    )
    try:
        service.start()
        now[0] = 1.0
        service._poll()
        assert len(mouse.clicks) == 1
        now[0] = 2.0
        service._poll()
        assert len(mouse.clicks) == 1
    finally:
        service.stop()


def test_native_macos_overlays_remain_onscreen_while_inactive(qt_app):
    import sys
    from types import SimpleNamespace

    if sys.platform != "darwin" or qt_app.platformName() != "cocoa":
        pytest.skip("Requires macOS with QT_QPA_PLATFORM=cocoa")

    import objc
    import Quartz
    from AppKit import NSApplication, NSRunningApplication, NSWindow, NSWorkspace
    from AppKit import (
        NSApplicationActivateIgnoringOtherApps, NSApplicationActivationPolicyRegular,
        NSBackingStoreBuffered, NSWindowStyleMaskClosable, NSWindowStyleMaskMiniaturizable,
        NSWindowStyleMaskResizable, NSWindowStyleMaskTitled,
    )
    from PySide6.QtCore import QEventLoop, QTimer
    from dwell_click.service import DwellClickService

    previous = NSWorkspace.sharedWorkspace().frontmostApplication()
    current = NSRunningApplication.currentApplication()
    if previous is None or previous.processIdentifier() == current.processIdentifier():
        pytest.skip("Requires another foreground application for deactivation")
    application = NSApplication.sharedApplication()
    original_policy = application.activationPolicy()
    target = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        ((240, 240), (640, 400)),
        NSWindowStyleMaskTitled | NSWindowStyleMaskClosable
        | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable,
        NSBackingStoreBuffered, False,
    )
    target.setReleasedWhenClosed_(False)
    target.setTitle_("Dwell overlay regression test")
    clicks = []
    now = [0.0]
    service = DwellClickService(
        mouse_controller=SimpleNamespace(click=lambda button: clicks.append(button)),
        position_provider=lambda: (500.0, 400.0),
        clock=lambda: now[0],
    )
    widgets = [
        service._overlay, service._zoom, service._resume_button.button,
        *service._context_menu.buttons.values(),
    ]

    def settle():
        loop = QEventLoop()
        QTimer.singleShot(400, loop.quit)
        loop.exec()

    def native(widget):
        return objc.objc_object(c_void_p=int(widget.winId())).window()

    def onscreen_ids():
        return {
            item["kCGWindowNumber"]
            for item in Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly
                | Quartz.kCGWindowListExcludeDesktopElements, 0,
            )
        }

    try:
        application.setActivationPolicy_(NSApplicationActivationPolicyRegular)
        target.makeKeyAndOrderFront_(None)
        settle()
        assert current.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
        application.activateIgnoringOtherApps_(True)
        settle()
        assert application.isActive()
        for index, widget in enumerate(widgets):
            widget.move(300 + index * 60, 300)
            widget.show()
        service._overlay.display((500, 400), 0.0)
        settle()
        assert previous.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
        settle()
        assert not application.isActive()
        visible = onscreen_ids()
        for widget in widgets:
            window = native(widget)
            assert not window.hidesOnDeactivate()
            assert window.windowNumber() in visible
        assert native(service._overlay).ignoresMouseEvents()

        for widget in widgets[1:]:
            widget.hide()
        service.start()
        service._timer.stop()
        now[0] = 0.5
        service._poll()
        settle()
        assert not application.isActive()
        assert service._overlay._progress == pytest.approx(0.5)
        assert native(service._overlay).windowNumber() in onscreen_ids()
        now[0] = 1.0
        service._poll()
        now[0] = 2.0
        service._poll()
        assert len(clicks) == 1
        assert not service._overlay.isVisible()
    finally:
        service.stop()
        for widget in widgets:
            widget.close()
        target.close()
        previous.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
        application.setActivationPolicy_(original_policy)


def test_ring_size_defaults_and_config_round_trip():
    settings = DwellSettings()
    assert settings.ring_diameter_px == 40
    assert settings.ring_thickness_px == 4

    config = {
        "enabled": True,
        "dwell_time_s": 2.0,
        "ring_diameter_px": 64,
        "ring_thickness_px": 9,
        "ring_color": "#00ff00",
    }
    loaded = DwellSettings.from_config(config)
    assert loaded.dwell_time_s == 2.0
    assert loaded.ring_diameter_px == 64
    assert loaded.ring_thickness_px == 9
    assert loaded.ring_color == "#00ff00"
    assert DwellSettings.from_config(loaded.to_config()) == loaded


def test_ring_resizes_and_stays_centred(qt_app):
    from dwell_click.overlay import DwellRing

    ring = DwellRing(diameter_px=40, thickness_px=4)
    try:
        ring.display((200, 200), 0.5)
        assert ring.width() == 48
        assert ring.x() + ring.width() // 2 == 200

        ring.set_size(100, 10)
        assert ring.width() == ring.height() == 120
        assert ring.x() + ring.width() // 2 == 200
        assert ring.y() + ring.height() // 2 == 200
    finally:
        ring.close()


def test_service_update_settings_resizes_the_ring(qt_app):
    from dwell_click.service import DwellClickService

    service = DwellClickService(DwellSettings(), position_provider=lambda: (0.0, 0.0))
    try:
        service.update_settings(
            DwellSettings(ring_diameter_px=80, ring_thickness_px=6, ring_color="#0000ff")
        )
        assert service._overlay.width() == 92
        assert service.settings.ring_color == "#0000ff"
    finally:
        service.stop()


def test_settings_dialog_emits_appearance_settings(qt_app, monkeypatch):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog
    from dwell_click.settings_dialog import DwellSettingsDialog

    dialog = DwellSettingsDialog(DwellSettings(ring_diameter_px=50, ring_thickness_px=5))
    emitted = []
    dialog.settings_applied.connect(emitted.append)
    assert dialog._ring_diameter.toolTip() and dialog._ring_color.toolTip()

    dialog._ring_diameter.setValue(70)
    dialog._ring_thickness.setValue(7)
    monkeypatch.setattr(QColorDialog, "getColor", staticmethod(lambda *a, **k: QColor("#112233")))
    dialog._ring_color.click()
    dialog._apply()

    assert emitted[-1]["ring_diameter_px"] == 70
    assert emitted[-1]["ring_thickness_px"] == 7
    assert emitted[-1]["ring_color"] == "#112233"


def test_color_button_ignores_cancelled_dialog(qt_app, monkeypatch):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog
    from dwell_click.widgets import ColorButton

    button = ColorButton("#ff0000")
    changes = []
    button.color_changed.connect(changes.append)
    monkeypatch.setattr(QColorDialog, "getColor", staticmethod(lambda *a, **k: QColor()))
    button.click()
    assert button.color == "#ff0000"
    assert changes == []
