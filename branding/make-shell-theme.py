#!/usr/bin/env python3
"""Writes the light and dark stylesheets of the Periphery shell extension from one template.

GNOME Shell's CSS has no variables, and it picks stylesheet-light.css or
stylesheet-dark.css by itself when the colour scheme changes.
!important is needed because Ubuntu's and Blur my Shell's styles are loaded too.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "overlay/usr/share/gnome-shell/extensions/periphery@periphery-os"

LIGHT = dict(text="#1D1D1F", dim="#5F5F64", menu="rgba(248,248,250,0.985)", edge="rgba(0,0,0,0.14)", rim="rgba(255,255,255,0.55)",
             card="rgba(0,0,0,0.055)", hover="rgba(0,0,0,0.10)", press="rgba(0,0,0,0.15)", solid="#F2F2F4", field="rgba(0,0,0,0.07)",
             accent="#2F7D61", accent_hover="#388E6F", slot="rgba(0,0,0,0.13)", dock="rgba(255,255,255,0.28)", dot="#1D1D1F")
DARK = dict(text="#F5F5F7", dim="#A1A1A6", menu="rgba(43,43,47,0.985)", edge="rgba(0,0,0,0.55)", rim="rgba(255,255,255,0.17)",
            card="rgba(255,255,255,0.075)", hover="rgba(255,255,255,0.13)", press="rgba(255,255,255,0.18)", solid="#232326", field="rgba(255,255,255,0.10)",
            accent="#368467", accent_hover="#409675", slot="rgba(255,255,255,0.20)", dock="rgba(58,58,63,0.36)", dot="#F5F5F7")

TEMPLATE = """/* Made by branding/make-shell-theme.py. Change it there. */

/* Top bar */
#panel, #panel.solid { background-color: rgba(0,0,0,0.10) !important; height: 30px; font-weight: 500; }
#panel:overview, #panel.unlock-screen, #panel.login-screen { background-color: transparent !important; }
#panel .panel-button { color: #FFFFFF !important; background-color: transparent !important; border: 3px solid transparent !important; border-radius: 9px !important; -natural-hpadding: 9px !important; -minimum-hpadding: 6px !important; transition-duration: 160ms; }
#panel .panel-button:hover, #panel .panel-button:focus { box-shadow: inset 0 0 0 100px rgba(255,255,255,0.18) !important; }
#panel .panel-button:active, #panel .panel-button:checked { box-shadow: inset 0 0 0 100px rgba(255,255,255,0.28) !important; }
#panel .panel-button.clock-display .clock { background-color: transparent !important; border: none !important; box-shadow: none !important; }
#panel .system-status-icon { icon-size: 16px; }
.periphery-logo-clock { width: 15px; height: 15px; }
.periphery-app-name { font-weight: 700; }

/* Menus, calendar, Quick Settings */
.popup-menu-content, .candidate-popup-content { background-color: @menu !important; color: @text !important; border: 1px solid @rim !important; border-radius: 15px !important; box-shadow: 0 3px 11px 0 rgba(0,0,0,0.26) !important; padding: 6px !important; }
.quick-settings { padding: 13px !important; border-radius: 20px !important; }
.popup-menu-item { color: @text !important; border-radius: 9px !important; padding: 7px 12px !important; transition-duration: 110ms; }
.popup-menu-item:hover, .popup-menu-item:focus, .popup-menu-item:selected { background-color: @accent !important; color: #FFFFFF !important; }
.popup-menu-item:active { background-color: @accent_hover !important; color: #FFFFFF !important; }
.popup-menu-item:insensitive { color: @dim !important; }
.popup-sub-menu { background-color: @card !important; border-radius: 9px !important; }
.popup-separator-menu-item .popup-separator-menu-item-separator { background-color: @press !important; }
.quick-toggle, .quick-toggle-menu, .message, .events-button, .world-clocks-button, .weather-button { background-color: @card !important; color: @text !important; border-radius: 13px !important; box-shadow: none !important; border: none !important; }
.quick-toggle:hover, .message:hover, .events-button:hover, .world-clocks-button:hover, .weather-button:hover { background-color: @hover !important; }
.quick-toggle:checked, .quick-toggle-has-menu .quick-toggle:checked, .quick-toggle-has-menu .quick-toggle-menu-button:checked { background-color: @accent !important; color: #FFFFFF !important; }
.quick-toggle:checked:hover, .quick-toggle-has-menu .quick-toggle:checked:hover, .quick-toggle-has-menu .quick-toggle-menu-button:checked:hover { background-color: @accent_hover !important; color: #FFFFFF !important; }
.quick-toggle-menu { background-color: @solid !important; }
.quick-settings .icon-button, .quick-settings-system-item .icon-button { background-color: @card !important; color: @text !important; }
.quick-settings .icon-button:hover { background-color: @hover !important; }
.slider { -barlevel-height: 6px; -barlevel-background-color: @slot !important; -barlevel-active-background-color: @accent !important; color: #FFFFFF !important; }
.calendar, .datemenu-today-button, .message-list { color: @text !important; background-color: transparent !important; }
.calendar .calendar-day, .calendar .calendar-day-heading { background-color: transparent !important; color: @text !important; }
.calendar .calendar-day-heading, .calendar .calendar-other-month { color: @dim !important; }
.calendar .calendar-day:hover, .calendar .calendar-day:focus { background-color: @hover !important; }
#calendarArea .calendar .calendar-day.calendar-today, #calendarArea .calendar .calendar-day.calendar-today:selected, #calendarArea .calendar .calendar-day.calendar-today:focus { background-color: @accent !important; color: #FFFFFF !important; box-shadow: none !important; }
#calendarArea .calendar .calendar-day.calendar-today:hover { background-color: @accent_hover !important; }
.calendar .calendar-month-header .pager-button, .calendar .calendar-month-header .calendar-month-label { background-color: transparent !important; color: @text !important; }
.calendar .calendar-month-header .pager-button:hover { background-color: @hover !important; }
.message-list .button, .message .message-header .message-close-button { background-color: @card !important; color: @text !important; }
.notification-banner, .osd-window, .resize-popup { background-color: @menu !important; color: @text !important; border: 1px solid @rim !important; border-radius: 16px !important; box-shadow: 0 8px 28px 0 rgba(0,0,0,0.28) !important; }
.osd-window .level { -barlevel-background-color: @slot !important; -barlevel-active-background-color: @text !important; }

/* Dock */
#dash .dash-background, #dashtodockContainer.bottom #dash .dash-background, #dashtodockContainer.dashtodock #dash .dash-background { background-color: @dock !important; border: 1px solid rgba(255,255,255,0.30) !important; border-radius: 23px !important; padding: 0 !important; box-shadow: none !important; }
#dashtodockContainer.bottom #dash { margin-bottom: 8px; }
#dashtodockContainer .app-well-app .overview-icon, #dashtodockContainer .show-apps .overview-icon, #dashtodockContainer .overview-tile .overview-icon { background-color: transparent !important; box-shadow: none !important; border: none !important; padding: 7px 5px !important; }
#dashtodockContainer .app-grid-running-dot, .app-grid-running-dot { background-color: @dot !important; }
#dashtodockContainer #dash .dash-item-container .overview-tile.focused .overview-icon, #dashtodockContainer #dash .dash-item-container .app-well-app.focused .overview-icon, #dashtodockContainer #dash .dash-item-container .overview-tile:hover .overview-icon, #dashtodockContainer #dash .dash-item-container .app-well-app:hover .overview-icon, #dashtodockContainer #dash .show-apps:hover .overview-icon, #dashtodockContainer #dash .show-apps:checked .overview-icon { background-color: transparent !important; background-image: none !important; box-shadow: none !important; border: none !important; }
.dash-label { background-color: @menu !important; color: @text !important; border: 1px solid @rim !important; border-radius: 9px !important; padding: 5px 12px !important; font-weight: 500; -y-offset: 30px !important; box-shadow: 0 3px 12px 0 rgba(0,0,0,0.22) !important; }
.show-apps-icon, .show-apps .show-apps-icon, .show-apps .overview-icon .show-apps-icon { color: #ECEDF1 !important; warning-color: #5C616B !important; }

/* The dock while the lens is over it: same tray, free to grow. */
.periphery-tray { background-color: @dock; border: 1px solid rgba(255,255,255,0.30); border-radius: 23px; }

/* Overview, switchers, dialogs */
.icon-grid .overview-tile, .icon-grid .overview-tile .overview-icon, .icon-grid .overview-tile .overview-icon StLabel, .app-folder-dialog .overview-icon, .app-folder-dialog .overview-icon StLabel, .app-folder-dialog .folder-name-label { color: #FFFFFF !important; }
.icon-grid .overview-tile.app-folder { background-color: rgba(255,255,255,0.16) !important; }
.page-navigation-arrow { background-color: rgba(255,255,255,0.18) !important; color: #FFFFFF !important; }
.page-indicator .page-indicator-icon { background-color: #FFFFFF !important; }
.overview-tile:hover .overview-icon, .overview-tile:focus .overview-icon { background-color: rgba(255,255,255,0.12); }
.search-entry, #overview .search-entry { background-color: rgba(255,255,255,0.18) !important; color: #FFFFFF !important; border: none !important; border-radius: 11px !important; box-shadow: none !important; }
.search-entry:focus { background-color: rgba(255,255,255,0.25) !important; }
.search-section-content, .switcher-list, .modal-dialog, .workspace-switcher, .run-dialog { background-color: @menu !important; color: @text !important; border: 1px solid @rim !important; border-radius: 20px !important; }
.search-section-content { color: @text !important; }
.switcher-list .item-box { color: @text !important; border-radius: 13px !important; }
.switcher-list .item-box:selected, .switcher-list .item-box:focus { background-color: @hover !important; }
.window-caption { background-color: @menu !important; color: @text !important; border-radius: 9px !important; }
.modal-dialog-button, .modal-dialog .button { background-color: @card !important; color: @text !important; border-radius: 10px !important; border: none !important; box-shadow: none !important; }
.modal-dialog-button:hover, .modal-dialog .button:hover { background-color: @hover !important; }
.modal-dialog-button:default, .button:default, .modal-dialog-button:focus { background-color: @accent !important; color: #FFFFFF !important; }
.prompt-dialog .prompt-dialog-password-entry, .run-dialog-entry { background-color: @field !important; color: @text !important; border: none !important; border-radius: 10px !important; }
StEntry:focus, .prompt-dialog .prompt-dialog-password-entry:focus, .run-dialog-entry:focus { box-shadow: inset 0 0 0 2px @accent !important; border-color: transparent !important; }

.app-folder-dialog { background-color: rgba(40,40,44,0.97) !important; color: #FFFFFF !important; border: 1px solid rgba(255,255,255,0.15) !important; border-radius: 28px !important; }

/* Search */
.periphery-search { background-color: @menu; border-radius: 19px; border: 1px solid @rim; box-shadow: 0 18px 54px 0 rgba(0,0,0,0.38); color: @text; }
.periphery-search-entry, .periphery-search-entry:focus { background-color: transparent !important; border: none !important; box-shadow: none !important; color: @text !important; caret-color: @accent; selection-background-color: @accent; font-size: 21px; padding: 13px 18px !important; min-height: 32px; }
.periphery-search-entry StIcon { padding-right: 12px; color: @dim; }
.periphery-search-entry StLabel.hint-text { color: @dim; margin-left: 0; }
.periphery-search-results { padding: 6px; border-top: 1px solid @card; }
.periphery-search-row { padding: 7px 11px; spacing: 12px; border-radius: 11px; }
.periphery-search-row:selected { background-color: @accent; color: #FFFFFF; }
.periphery-search-kind { color: @dim; }
.periphery-search-row:selected .periphery-search-kind { color: rgba(255,255,255,0.78); }
.periphery-search-none { color: @dim; padding: 12px 14px; }

/* The Corner */
.periphery-corner { background-color: @menu; border-radius: 9999px; border: 1px solid @rim; box-shadow: 0 8px 50px 0 rgba(0,0,0,0.34); }
.periphery-corner-item { padding: 4px 8px; border-radius: 12px; background-color: transparent; color: @text; }
.periphery-corner-item:focus { background-color: @hover; }
.periphery-corner-label { font-size: 12px; font-weight: 500; padding-top: 5px; }
.periphery-corner-text { padding: 0 30px 34px 0; color: @text; }
.periphery-corner-title { font-size: 25px; font-weight: 700; }
.periphery-corner-subtitle { font-size: 13px; color: @dim; }
"""


def fill(colors):
    css = TEMPLATE
    for name in sorted(colors, key=len, reverse=True):
        css = css.replace("@" + name, colors[name])
    return css


for name, colors in (("light", LIGHT), ("dark", DARK)):
    (OUT / f"stylesheet-{name}.css").write_text(fill(colors))
print("Wrote stylesheet-light.css and stylesheet-dark.css")
