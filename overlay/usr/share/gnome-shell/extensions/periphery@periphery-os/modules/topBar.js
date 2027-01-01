// Top bar: the logo (a small clock), the name of the app in front, search, and the date on the right.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as SystemActions from 'resource:///org/gnome/shell/misc/systemActions.js';

const open = id => Shell.AppSystem.get_default().lookup_app(id)?.activate();

// Periphery's logo. The dot sits where the hour hand of a clock would be.
const LogoClock = GObject.registerClass(
class LogoClock extends St.DrawingArea {
    _init() {
        super._init({style_class: 'periphery-logo-clock', y_align: Clutter.ActorAlign.CENTER});
        Main.panel.statusArea.dateMenu._clock.connectObject('notify::clock', () => this.queue_repaint(), this);
    }

    vfunc_repaint() {
        const cr = this.get_context();
        const [width, height] = this.get_surface_size();
        const size = Math.min(width, height), middle = size / 2;
        const now = GLib.DateTime.new_now_local();
        const angle = ((now.get_hour() % 12) + now.get_minute() / 60) * Math.PI / 6 - Math.PI / 2;
        cr.setSourceRGBA(1, 1, 1, 1);
        cr.arc(middle, middle, size * 0.48, 0, 2 * Math.PI);
        cr.fill();
        cr.setSourceRGBA(0.16, 0.24, 0.21, 1);
        cr.arc(middle + Math.cos(angle) * size * 0.26, middle + Math.sin(angle) * size * 0.26, size * 0.125, 0, 2 * Math.PI);
        cr.fill();
        cr.$dispose();
    }
});

const LogoMenu = GObject.registerClass(
class LogoMenu extends PanelMenu.Button {
    _init() {
        super._init(0.0, 'Periphery');
        this.add_child(new LogoClock());
        const system = SystemActions.getDefault();
        const add = (label, run) => this.menu.addAction(label, run);
        const line = () => this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        add('About Periphery', () => open('gnome-about-panel.desktop'));
        line();
        add('Settings', () => open('org.gnome.Settings.desktop'));
        add('Focus', () => open('periphery-focus.desktop'));
        add('Software', () => open('org.gnome.Software.desktop'));
        line();
        // Only offer what this computer and session allow: the live USB can't lock, for example.
        const items = [
            [add('Lock', () => system.activateLockScreen()), 'can-lock-screen'],
            [add('Log Out…', () => system.activateLogout()), 'can-logout'],
            [add('Sleep', () => system.activateSuspend()), 'can-suspend'],
            [add('Restart…', () => system.activateRestart()), 'can-restart'],
            [add('Shut Down…', () => system.activatePowerOff()), 'can-power-off'],
        ];
        for (const [item, property] of items)
            system.bind_property(property, item, 'visible', GObject.BindingFlags.SYNC_CREATE);
        this.menu.connect('open-state-changed', (_menu, isOpen) => {
            if (isOpen)
                system.forceUpdate();
        });
    }
});

const AppName = GObject.registerClass(
class AppName extends PanelMenu.Button {
    _init() {
        super._init(0.0, 'Current app', true);
        this.reactive = false;
        this.can_focus = false;
        this._label = new St.Label({style_class: 'periphery-app-name', y_align: Clutter.ActorAlign.CENTER});
        this.add_child(this._label);
        this._tracker = Shell.WindowTracker.get_default();
        this._tracker.connectObject('notify::focus-app', () => this._sync(), this);
        Main.overview.connectObject('showing', () => this._sync(), 'hidden', () => this._sync(), this);
        this._sync();
    }

    _sync() {
        const app = Main.overview.visible ? null : this._tracker.focus_app;
        this._label.text = app?.get_name() ?? 'Periphery';
    }
});

const SearchButton = GObject.registerClass(
class SearchButton extends PanelMenu.Button {
    _init(toggle) {
        super._init(0.0, 'Search', true);
        this.add_child(new St.Icon({icon_name: 'system-search-symbolic', style_class: 'system-status-icon'}));
        const click = new Clutter.ClickGesture();
        click.connect('recognize', () => toggle());
        this.add_action(click);
        this.connect('key-press-event', (_actor, event) => {
            if (![Clutter.KEY_Return, Clutter.KEY_space].includes(event.get_key_symbol()))
                return Clutter.EVENT_PROPAGATE;
            toggle();
            return Clutter.EVENT_STOP;
        });
    }
});

export class TopBar {
    constructor(toggleSearch) {
        const {statusArea} = Main.panel;
        this._activities = statusArea.activities;
        this._date = statusArea.dateMenu;
        this._activities?.container.hide();
        this._moveDate(Main.panel._rightBox, Clutter.ActorAlign.END);

        this._buttons = [new LogoMenu(), new AppName(), new SearchButton(toggleSearch)];
        Main.panel.addToStatusArea('periphery-menu', this._buttons[0], 0, 'left');
        Main.panel.addToStatusArea('periphery-app', this._buttons[1], 1, 'left');
        Main.panel.addToStatusArea('periphery-search', this._buttons[2], 0, 'right');
    }

    _moveDate(box, bannerAlignment) {
        const {container} = this._date;
        container.get_parent()?.remove_child(container);
        box.add_child(container);
        Main.messageTray.bannerAlignment = bannerAlignment;
    }

    destroy() {
        this._buttons.forEach(button => button.destroy());
        this._moveDate(Main.panel._centerBox, Clutter.ActorAlign.CENTER);
        // When the screen locks, GNOME has just hidden these two: leave them hidden.
        const {left, center} = Main.sessionMode.panel;
        if (left.includes('activities'))
            this._activities?.container.show();
        if (!center.includes('dateMenu'))
            this._date.container.hide();
    }
}
