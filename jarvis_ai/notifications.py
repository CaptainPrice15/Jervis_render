from __future__ import annotations

import logging

_WINRT = None
_PLYER = None


def _init_winrt() -> bool:
    global _WINRT
    if _WINRT is not None:
        return _WINRT
    try:
        import winrt.windows.ui.notifications as notifications
        import winrt.windows.data.xml.dom as dom
        _WINRT = (notifications, dom)
        return True
    except ImportError:
        _WINRT = False
        return False


def _init_plyer() -> bool:
    global _PLYER
    if _PLYER is not None:
        return _PLYER
    try:
        from plyer import notification
        _PLYER = notification
        return True
    except (ImportError, Exception):
        _PLYER = False
        return False


def send_notification(title: str, message: str, app_id: str = "Jervis AI") -> bool:
    if _init_winrt():
        return _send_winrt(title, message, app_id)
    if _init_plyer():
        return _send_plyer(title, message)
    logging.warning(f"Notification not sent (no backend): {title} - {message}")
    return False


def _send_winrt(title: str, message: str, app_id: str) -> bool:
    try:
        notifications, dom = _WINRT
        toast_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<toast>
    <visual>
        <binding template="ToastGeneric">
            <text>{title}</text>
            <text>{message}</text>
        </binding>
    </visual>
</toast>"""
        xml_doc = dom.XmlDocument()
        xml_doc.load_xml(toast_xml)
        toast = notifications.ToastNotification(xml_doc)
        notifier = notifications.ToastNotificationManager.create_toast_notifier(app_id)
        notifier.show(toast)
        return True
    except Exception as e:
        logging.warning(f"WinRT notification failed: {e}")
        return False


def _send_plyer(title: str, message: str) -> bool:
    try:
        _PLYER.notify(title=title, message=message, app_name="Jervis AI", timeout=5)
        return True
    except Exception as e:
        logging.warning(f"Plyer notification failed: {e}")
        return False
