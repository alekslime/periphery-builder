// The icons under the pointer grow, like a lens moving along the dock.
// Ubuntu Dock clips its icons, so the large ones are live copies drawn above it.
// The icon under the pointer never moves sideways, so clicks still land on the real one.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const UBUNTU_DOCK = 'ubuntu-dock@ubuntu.com';
const GROWTH = 0.45;
const REACH = 1.45;     // how many icons wide the lens is
const SPEED = 17;       // higher settles sooner
const REST_CHECK = 50;  // ms between looks at a resting pointer

export class Dock {
    constructor() {
        this._layer = new Clutter.Actor({reactive: false});
        Main.layoutManager.uiGroup.add_child(this._layer);
        this._tray = new St.Widget({style_class: 'periphery-tray', visible: false});
        this._layer.add_child(this._tray);
        this._lens = [];
        this._amount = 0;       // 0 flat, 1 fully grown
        // The dock is rebuilt when its settings or the monitors change, so look for it again and again.
        this._watch = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 2, () => {
            this._attach();
            return GLib.SOURCE_CONTINUE;
        });
        this._attach();
    }

    _attach() {
        const dock = Main.extensionManager.lookup(UBUNTU_DOCK)?.stateObj;
        const dash = (dock?.dockManager ?? global.dashToDock ?? Main.overview.dash?._dockManager)?.mainDock?.dash ?? this._findDash();
        if (!dash || dash === this._dash)
            return;
        this._detach();
        this._dash = dash;
        dash.connectObject('destroy', () => {
            this._dash = null;
            this._clear();
        }, this);
        // An app opened or closed: start over with the new row of icons.
        dash._box.connectObject('child-added', () => this._clear(), 'child-removed', () => this._clear(), this);
        this._motion = global.stage.connect('captured-event', (_stage, event) => {
            if (event.type() === Clutter.EventType.MOTION)
                this._onMotion(event.get_coords());
            return Clutter.EVENT_PROPAGATE;
        });
    }

    _findDash() {
        const container = Main.layoutManager.uiGroup.get_children().find(a => a.name === 'dashtodockContainer');
        return container?.dash ?? null;
    }

    _detach() {
        if (this._motion)
            global.stage.disconnect(this._motion);
        this._motion = 0;
        this._dash?._box.disconnectObject(this);
        this._dash?.disconnectObject(this);
        this._dash = null;
        this._clear();
    }

    _isInside(x, y) {
        const dash = this._dash;
        if (!dash?.mapped || Main.modalCount)
            return false;
        const [left, top] = dash.get_transformed_position(), [width, height] = dash.get_transformed_size();
        return x >= left && x <= left + width && y >= top && y <= top + height;
    }

    _onMotion([x, y]) {
        if (!this._isInside(x, y) || !St.Settings.get().enable_animations)
            return;
        if (!this._lens.length)
            this._copy();
        if (this._lens.length)
            this._run();
    }

    _copy() {
        const items = [...this._dash._box.get_children(), this._dash._showAppsIcon].filter(item => item?.visible && item.mapped);
        for (const item of items) {
            const source = item.child;
            // The thin line between pinned and open apps has no icon.
            if (!source?.mapped || !(source.icon ?? item.icon) || source.width < 1)
                continue;
            const [x, y] = source.get_transformed_position();
            const clone = new Clutter.Clone({source, x, y, width: source.width, height: source.height});
            clone.set_pivot_point(0.5, 1);
            this._layer.add_child(clone);
            this._lens.push({clone, source, middle: x + source.width / 2, size: source.width});
        }
        this._lens.sort((a, b) => a.middle - b.middle);

        const plain = this._dash._background;
        const [x, y] = plain.get_transformed_position();
        this._rest = {x, width: plain.width};
        this._tray.set_position(x, y);
        this._tray.set_size(plain.width, plain.height);
        this._tray.show();
        plain.opacity = 0;

        // Just above the dock, below menus and the Corner.
        let dock = this._dash;
        while (dock.get_parent() && dock.get_parent() !== Main.layoutManager.uiGroup)
            dock = dock.get_parent();
        Main.layoutManager.uiGroup.set_child_above_sibling(this._layer, dock);
    }

    _run() {
        if (this._timeline)
            return;
        this._stopResting();
        this._last = GLib.get_monotonic_time();
        this._timeline = new Clutter.Timeline({actor: this._layer, duration: 1000, repeat_count: -1});
        this._timeline.connect('new-frame', () => this._frame());
        this._timeline.start();
    }

    // Windows get the pointer's movements, not us, so look where it is instead of waiting to be told.
    _goToRest() {
        this._timeline.stop();
        this._timeline = null;
        this._resting = GLib.timeout_add(GLib.PRIORITY_DEFAULT, REST_CHECK, () => {
            const [x, y] = global.get_pointer();
            if (x === this._pointer && this._isInside(x, y))
                return GLib.SOURCE_CONTINUE;
            this._resting = 0;
            this._run();
            return GLib.SOURCE_REMOVE;
        });
    }

    _stopResting() {
        if (this._resting)
            GLib.source_remove(this._resting);
        this._resting = 0;
    }

    _frame() {
        const [x, y] = global.get_pointer();
        const inside = this._isInside(x, y);
        if (inside)
            this._pointer = x;
        this._target = inside ? 1 : 0;
        const now = GLib.get_monotonic_time();
        const pull = 1 - Math.exp(-Math.min((now - this._last) / 1e6, 0.034) * SPEED);
        this._last = now;
        this._amount += (this._target - this._amount) * pull;
        this._focus = this._focus === undefined ? this._pointer : this._focus + (this._pointer - this._focus) * Math.min(1, pull * 2.4);
        if (!inside && this._amount < 0.004) {
            this._clear();
            return;
        }
        if (inside && this._amount > 0.998 && Math.abs(this._focus - this._pointer) < 0.3)
            this._goToRest();
        const grown = this._lens.map(icon => {
            const far = (icon.middle - this._focus) / (icon.size * REACH);
            return GROWTH * this._amount * Math.exp(-far * far);
        });
        // Room taken by the growth, measured outwards from the pointer.
        let before = 0;
        const edges = this._lens.map((icon, i) => {
            const start = before;
            before += grown[i] * icon.size;
            return start;
        });
        let fixed = before / 2;
        this._lens.forEach((icon, i) => {
            const from = icon.middle - icon.size * 0.62, to = icon.middle + icon.size * 0.62;
            if (this._focus >= from && this._focus <= to)
                fixed = edges[i] + grown[i] * icon.size * (this._focus - from) / (to - from);
        });
        this._lens.forEach((icon, i) => {
            icon.clone.set_scale(1 + grown[i], 1 + grown[i]);
            icon.clone.translation_x = edges[i] + grown[i] * icon.size / 2 - fixed;
            icon.source.opacity = 0;
        });
        this._stretch(before, before / 2 - fixed);
    }

    // The tray widens with its icons.
    _stretch(extra, shift) {
        this._tray.width = this._rest.width + extra;
        this._tray.x = this._rest.x - extra / 2 + shift;
    }

    _clear() {
        this._timeline?.stop();
        this._timeline = null;
        for (const {clone, source} of this._lens) {
            if (this._dash && source.get_stage())     // otherwise the real icon is already gone
                source.opacity = 255;
            clone.destroy();
        }
        this._lens = [];
        this._amount = 0;
        this._focus = undefined;
        this._stopResting();
        this._tray.hide();
        if (this._dash)
            this._dash._background.opacity = 255;
    }

    destroy() {
        GLib.source_remove(this._watch);
        this._detach();
        this._layer.destroy();
    }
}
