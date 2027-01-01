// The Corner: push the pointer into the bottom right corner and help slides out.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {SOFT, animate, mix} from './spring.js';

const RADIUS = 366;
const ORBIT = 272;      // distance of the icons from the corner
const SWEEP = 58;       // degrees each icon travels along the edge
const ICON = 50;
const DWELL = 120;      // ms in the corner before it opens, so passing by does nothing

const ITEMS = [
    ['Hints', 'periphery-stuck', 'periphery-stuck.desktop', 10],
    ['Library', 'periphery-library', 'periphery-library.desktop', 33],
    ['Manuals', 'org.gnome.Yelp', 'org.gnome.Yelp.desktop', 56],
    ['My Notes', 'org.gnome.TextEditor', 'org.gnome.TextEditor.desktop', 79],
];

export class Corner {
    constructor() {
        this._open = false;
        this._stops = [];
        this._size = RADIUS * St.ThemeContext.get_for_stage(global.stage).scale_factor;

        this._trigger = new St.Widget({reactive: true, width: 2, height: 2});
        this._trigger.connect('enter-event', () => {
            this._cancelDwell();
            this._dwellId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, DWELL, () => {
                this._dwellId = 0;
                this.open();
                return GLib.SOURCE_REMOVE;
            });
        });
        this._trigger.connect('leave-event', () => this._cancelDwell());
        Main.layoutManager.addChrome(this._trigger, {trackFullscreen: true});

        this._build();
        Main.layoutManager.connectObject('monitors-changed', () => this._place(), this);
        this._place();
    }

    _build() {
        // Covers the screen while open, so a click anywhere else closes it.
        this._cover = new St.Widget({reactive: true, visible: false, can_focus: true});
        // Presses on the items pass through here too, so only those outside the circle close it.
        const press = (_actor, event) => this._distance(event) > this._size ? this.close() : Clutter.EVENT_PROPAGATE;
        this._cover.connect('button-press-event', press);
        this._cover.connect('touch-event', press);
        this._cover.connect('key-press-event', (_actor, event) => this._onKey(event));
        this._cover.connect('motion-event', (_actor, event) => {
            // Leaving closes it, but only after being inside: with the keyboard the pointer may be anywhere.
            const distance = this._distance(event);
            if (distance < this._size)
                this._entered = true;
            else if (this._entered && distance > this._size * 1.2)
                this.close();
            return Clutter.EVENT_PROPAGATE;
        });

        this._disc = new St.Widget({style_class: 'periphery-corner', reactive: true});
        this._disc.set_pivot_point(0.5, 0.5);
        this._cover.add_child(this._disc);

        this._title = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'periphery-corner-text'});
        this._title.add_child(new St.Label({text: 'Stuck?', style_class: 'periphery-corner-title', x_align: Clutter.ActorAlign.END}));
        for (const text of ['Start with what you', 'already tried.'])
            this._title.add_child(new St.Label({text, style_class: 'periphery-corner-subtitle', x_align: Clutter.ActorAlign.END}));
        this._cover.add_child(this._title);

        this._items = ITEMS.map(([name, icon, app, angle]) => {
            const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL});
            const picture = new St.Icon({icon_name: icon, icon_size: ICON, x_align: Clutter.ActorAlign.CENTER});
            picture.set_pivot_point(0.5, 0.5);
            box.add_child(picture);
            box.add_child(new St.Label({text: name, style_class: 'periphery-corner-label', x_align: Clutter.ActorAlign.CENTER}));
            const button = new St.Button({child: box, can_focus: true, style_class: 'periphery-corner-item', accessible_name: name});
            button.connect('clicked', () => {
                this.close();
                Shell.AppSystem.get_default().lookup_app(app)?.activate();
            });
            const grow = () => {
                const from = picture.scale_x, to = button.hover || button.has_key_focus() ? 1.14 : 1;
                picture._stop?.();
                picture._stop = animate(picture, {duration: 350, step: p => picture.set_scale(mix(from, to, p), mix(from, to, p))});
            };
            button.connect('notify::hover', grow);
            button.connect('key-focus-in', grow);
            button.connect('key-focus-out', grow);
            this._cover.add_child(button);
            return {button, angle};
        });
        Main.layoutManager.addTopChrome(this._cover);
    }

    _distance(event) {
        const [x, y] = event.get_coords();
        const {x: left, y: top, width, height} = Main.layoutManager.primaryMonitor;
        return Math.hypot(left + width - x, top + height - y);
    }

    _place() {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        const {x, y, width, height} = monitor;
        this._trigger.set_position(x + width - 2, y + height - 2);
        this._cover.set_position(x, y);
        this._cover.set_size(width, height);
        this._cover.clip_to_allocation = true;
        this._disc.set_size(this._size * 2, this._size * 2);
        this._disc.set_position(width - this._size, height - this._size);
        const [, , w, h] = this._title.get_preferred_size();
        this._title.set_position(width - w, height - h);
        this._settle(this._open ? 1 : 0);
    }

    // Puts one item on the circle; progress 0 is below the edge of the screen, 1 is its place.
    _turn({button, angle}, progress) {
        const turn = (angle - SWEEP * (1 - progress)) * Math.PI / 180;
        const radius = ORBIT * this._size / RADIUS;
        const [, , w, h] = button.get_preferred_size();
        button.set_position(
            Math.round(this._cover.width - Math.cos(turn) * radius - w / 2),
            Math.round(this._cover.height - Math.sin(turn) * radius - h / 2));
        button.opacity = Math.min(255, Math.max(0, Math.round(progress * 3 * 255)));
    }

    _settle(value) {
        this._disc.set_scale(Math.max(value, 0.02), Math.max(value, 0.02));
        this._items.forEach(item => this._turn(item, value));
        this._title.opacity = value * 255;
    }

    open() {
        if (this._open || Main.modalCount > 0 || Main.layoutManager.primaryMonitor?.inFullscreen)
            return;
        this._grab = Main.pushModal(this._cover, {actionMode: Shell.ActionMode.POPUP});
        this._open = true;
        this._entered = false;
        this._stop();
        this._settle(0);
        this._cover.show();
        this._cover.grab_key_focus();
        this._stops = [
            animate(this._disc, {duration: 550, step: p => this._disc.set_scale(mix(0.02, 1, p), mix(0.02, 1, p))}),
            ...this._items.map((item, i) => animate(item.button, {duration: 680, delay: 40 + i * 35, step: p => this._turn(item, p)})),
            animate(this._title, {duration: 420, delay: 140, curve: SOFT, step: p => {
                this._title.opacity = p * 255;
                this._title.translation_y = 10 * (1 - p);
            }}),
        ];
    }

    close() {
        if (!this._open)
            return Clutter.EVENT_STOP;
        this._open = false;
        Main.popModal(this._grab);
        this._grab = null;
        this._stop();
        const from = this._disc.scale_x;
        this._stops = [animate(this._disc, {
            duration: 300, curve: SOFT,
            step: p => this._settle(mix(from, 0, p)),
            done: () => this._cover.hide(),
        })];
        return Clutter.EVENT_STOP;
    }

    toggle() {
        if (this._open)
            this.close();
        else
            this.open();
    }

    _onKey(event) {
        const key = event.get_key_symbol();
        if (key === Clutter.KEY_Escape)
            return this.close();
        const step = {
            [Clutter.KEY_Up]: 1, [Clutter.KEY_Right]: 1, [Clutter.KEY_Tab]: 1,
            [Clutter.KEY_Down]: -1, [Clutter.KEY_Left]: -1, [Clutter.KEY_ISO_Left_Tab]: -1,
        }[key];
        if (!step)
            return Clutter.EVENT_PROPAGATE;
        const now = this._items.findIndex(({button}) => button.has_key_focus());
        const next = now < 0 ? 0 : (now + step + this._items.length) % this._items.length;
        this._items[next].button.grab_key_focus();
        return Clutter.EVENT_STOP;
    }

    _cancelDwell() {
        if (this._dwellId)
            GLib.source_remove(this._dwellId);
        this._dwellId = 0;
    }

    _stop() {
        this._stops.forEach(stop => stop());
        this._stops = [];
    }

    destroy() {
        this._cancelDwell();
        this._stop();
        if (this._grab)
            Main.popModal(this._grab);
        Main.layoutManager.disconnectObject(this);
        this._trigger.destroy();
        this._cover.destroy();
    }
}
