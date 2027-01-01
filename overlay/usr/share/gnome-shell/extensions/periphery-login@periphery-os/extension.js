// The login and lock screens: a ring clock over the desert. The password box and all
// the checking stay GNOME's own; this only changes where things are and how they look.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import GnomeDesktop from 'gi://GnomeDesktop';
import St from 'gi://St';

import * as Background from 'resource:///org/gnome/shell/ui/background.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {LoginDialog} from 'resource:///org/gnome/shell/gdm/loginDialog.js';
import {UnlockDialog} from 'resource:///org/gnome/shell/ui/unlockDialog.js';
import {Avatar} from 'resource:///org/gnome/shell/ui/userWidget.js';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

import {SOFT, animate} from '../periphery@periphery-os/modules/spring.js';

// Shares of the screen's height.
const RING_SIZE = 0.37, RING_MIDDLE = 0.275, PROMPT_MIDDLE = 0.75;
const PICTURE_BRIGHTNESS = 0.82;    // so white text is readable over a bright sky

// A thin circle with the time inside. The dot is the hour hand.
const RingClock = GObject.registerClass(
class RingClock extends St.Widget {
    _init() {
        super._init({layout_manager: new Clutter.BinLayout(), style_class: 'periphery-ring-clock'});
        this._ring = new St.DrawingArea({x_expand: true, y_expand: true});
        this._ring.connect('repaint', () => this._paint());
        const words = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER, x_expand: true, y_expand: true,
        });
        this._time = new St.Label({style_class: 'periphery-ring-time', x_align: Clutter.ActorAlign.CENTER});
        this._date = new St.Label({style_class: 'periphery-ring-date', x_align: Clutter.ActorAlign.CENTER});
        words.add_child(this._time);
        words.add_child(this._date);
        this.add_child(this._ring);
        this.add_child(words);

        this._drawn = 1;
        this._clock = new GnomeDesktop.WallClock({time_only: true});
        this._clock.connectObject('notify::clock', () => this._update(), this);
        this.connect('destroy', () => this._clock.run_dispose());
        this._update();
    }

    _update() {
        this._time.text = this._clock.clock.trim();
        this._date.text = new Date().toLocaleDateString(undefined, {weekday: 'long', day: 'numeric', month: 'long'});
        this._ring.queue_repaint();
    }

    setDiameter(pixels) {
        const {scaleFactor} = St.ThemeContext.get_for_stage(global.stage);
        this.set_size(pixels, pixels);
        this._time.style = `font-size: ${Math.round(pixels / scaleFactor * 0.27)}px;`;
        this._date.style = `font-size: ${Math.round(pixels / scaleFactor * 0.056)}px;`;
    }

    // The circle draws itself while the dot travels to its hour.
    appear() {
        animate(this, {duration: 1300, curve: SOFT, step: progress => {
            this._drawn = progress;
            this._ring.queue_repaint();
        }});
    }

    _paint() {
        const cr = this._ring.get_context();
        const [width, height] = this._ring.get_surface_size();
        const size = Math.min(width, height), radius = size * 0.47, top = -Math.PI / 2;
        const now = GLib.DateTime.new_now_local();
        const hour = ((now.get_hour() % 12) + now.get_minute() / 60) * Math.PI / 6;
        cr.translate(width / 2, height / 2);
        cr.setLineWidth(Math.max(1.5, size * 0.006));
        cr.setSourceRGBA(1, 1, 1, 0.72);
        cr.arc(0, 0, radius, top, top + 2 * Math.PI * this._drawn);
        cr.stroke();
        const angle = top + hour * this._drawn;
        cr.setSourceRGBA(0.945, 0.933, 0.894, 1);
        cr.arc(Math.cos(angle) * radius, Math.sin(angle) * radius, size * 0.027, 0, 2 * Math.PI);
        cr.fill();
        cr.$dispose();
    }
});

// The lock screen: ring above, password below, notifications between them.
const LockLayout = GObject.registerClass(
class LockLayout extends Clutter.LayoutManager {
    _init(parts) {
        super._init();
        this._parts = parts;
    }

    vfunc_get_preferred_width() {
        return [0, 0];
    }

    vfunc_get_preferred_height() {
        return [0, 0];
    }

    vfunc_allocate(container, box) {
        const {ring, prompt, hint, notifications, buttons} = this._parts;
        const [width, height] = box.get_size();
        const place = (actor, middle, most = height) => {
            const [, , wide, high] = actor.get_preferred_size();
            const h = Math.min(high, most);
            const x = Math.floor((width - wide) / 2), y = Math.floor(Math.min(middle - h / 2, height - h));
            actor.allocate(new Clutter.ActorBox({x1: x, y1: y, x2: x + wide, y2: y + h}));
        };
        const diameter = Math.floor(height * RING_SIZE);
        ring.setDiameter(diameter);
        place(ring, height * RING_MIDDLE);
        place(prompt, height * PROMPT_MIDDLE);
        place(hint, height * 0.93);
        const ringEnd = height * RING_MIDDLE + diameter / 2, room = height * 0.16;
        place(notifications, ringEnd + room / 2, room);
        if (buttons.visible) {
            const [, , wide, high] = buttons.get_preferred_size();
            const x = buttons.get_text_direction() === Clutter.TextDirection.RTL ? 0 : width - wide;
            buttons.allocate(new Clutter.ActorBox({x1: x, y1: height - high, x2: x + wide, y2: height}));
        }
    }
});

function dressLockScreen(dialog) {
    const {_stack: prompt, _clock: hint, _notificationsBox: notifications, _menuButtons: buttons} = dialog;
    const main = prompt.get_parent();
    const ring = new RingClock();
    hint._time.hide();
    hint._date.hide();
    prompt.remove_child(hint);
    main.add_child(hint);
    main.add_child(ring);
    main.layout_manager = new LockLayout({ring, prompt, hint, notifications, buttons});
    ring.appear();
}

function dressLoginScreen(dialog) {
    const group = dialog.get_parent();
    dialog.set_style(null);     // the picture below replaces Ubuntu's

    const scene = new St.Widget();
    const ring = new RingClock();
    let pictures = [];
    const build = () => {
        pictures.forEach(picture => picture.destroy());
        scene.destroy_all_children();
        pictures = Main.layoutManager.monitors.map(({x, y, width, height}, monitorIndex) => {
            const container = new St.Widget({x, y, width, height, clip_to_allocation: true});
            scene.add_child(container);
            return new Background.BackgroundManager({container, monitorIndex, controlPosition: false});
        });
        scene.add_child(new St.Widget({
            style_class: 'periphery-login-shade', width: global.stage.width, height: global.stage.height,
        }));
        const {x, y, width, height} = Main.layoutManager.primaryMonitor;
        const diameter = Math.floor(height * RING_SIZE);
        ring.setDiameter(diameter);
        ring.set_position(Math.floor(x + (width - diameter) / 2), Math.floor(y + height * RING_MIDDLE - diameter / 2));
        // With many accounts the list scrolls instead of running under the ring.
        const {scaleFactor} = St.ThemeContext.get_for_stage(global.stage);
        dialog._userList.style = `max-height: ${Math.floor(height * 0.34 / scaleFactor)}px;`;
    };
    group.insert_child_below(scene, dialog);
    group.insert_child_below(ring, dialog);
    build();
    Main.layoutManager.connectObject('monitors-changed', build, ring);
    dialog.connect('destroy', () => {
        pictures.forEach(picture => picture.destroy());
        scene.destroy();
        ring.destroy();
    });
    Main.panel.statusArea.dateMenu?.container.hide();   // the ring tells the time
    ring.appear();
}

export default class PeripheryLogin extends Extension {
    enable() {
        this._injections = new InjectionManager();
        const safely = (dress, dialog) => {
            if (dialog._peripheryDressed)
                return;
            dialog._peripheryDressed = true;
            try {
                dress(dialog);
            } catch (error) {
                logError(error, 'Periphery: this screen keeps its plain look');
            }
        };
        const onOpen = (type, dress) => this._injections.overrideMethod(type.prototype, 'open', open => function () {
            safely(dress, this);
            return open.call(this);
        });

        if (Main.sessionMode.isGreeter) {
            onOpen(LoginDialog, dressLoginScreen);
            this._injections.overrideMethod(LoginDialog.prototype, '_getCenterActorAllocation', original => function (box, actor) {
                const place = original.call(this, box, actor);
                const height = place.y2 - place.y1, screen = box.y2 - box.y1;
                place.y1 = Math.floor(Math.min(box.y1 + screen * PROMPT_MIDDLE - height / 2, box.y2 - height));
                place.y2 = place.y1 + height;
                return place;
            });
            // One account: no list to choose from, straight to the password.
            this._injections.overrideMethod(LoginDialog.prototype, '_loadUserList', original => function () {
                const first = !this._userListLoaded;
                original.call(this);
                const [item, ...others] = this._userList._items.values();
                if (first && item && !others.length && this._userSelectionBox.visible)
                    this._userList.emit('activate', item);
            });
            if (Main.screenShield?._dialog)
                safely(dressLoginScreen, Main.screenShield._dialog);
        } else {
            onOpen(UnlockDialog, dressLockScreen);
            this._injections.overrideMethod(UnlockDialog.prototype, '_updateBackgroundEffects', () => function () {
                for (const widget of this._backgroundGroup)
                    widget.get_effect('blur')?.set({brightness: PICTURE_BRIGHTNESS, radius: 0});
            });
        }

        // No photo yet: the first letter of the name instead of a grey figure.
        this._injections.overrideMethod(Avatar.prototype, 'update', original => function () {
            original.call(this);
            const name = this._user?.get_real_name?.() || this._user?.get_user_name?.();
            if (!name || !this.child)
                return;
            this.add_style_class_name('periphery-avatar');
            this.child = new St.Label({
                text: [...name][0].toUpperCase(), style: `font-size: ${Math.round(this._iconSize * 0.42)}px;`,
                x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER, x_expand: true, y_expand: true,
            });
        });
    }

    disable() {
        this._injections.clear();
        this._injections = null;
    }
}
