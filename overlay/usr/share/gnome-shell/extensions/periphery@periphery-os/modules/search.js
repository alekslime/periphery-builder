// Search: one box for apps and for everything in the Library.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {SOFT, animate, mix} from './spring.js';

const LIBRARY = '/usr/share/periphery-library/library.json';
const MAX_RESULTS = 7;
const KINDS = {book: 'Book', course: 'Course', practice: 'Practice', reference: 'Reference', read: 'Read', video: 'Video'};

function loadLibrary() {
    try {
        const [, bytes] = GLib.file_get_contents(LIBRARY);
        return JSON.parse(new TextDecoder().decode(bytes)).subjects.flatMap(subject =>
            subject.items.map(([kind, title, url]) => ({title, url, kind: KINDS[kind] ?? 'Library', words: `${title} ${subject.name}`.toLowerCase()})));
    } catch (error) {
        logError(error, 'Periphery: the Library could not be read');
        return [];
    }
}

export class Search {
    constructor() {
        this._rows = [];
        this._selected = 0;
        this._cover = new St.Widget({reactive: true, visible: false});
        this._cover.connect('button-press-event', () => this.close());
        this._box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'periphery-search', reactive: true});
        this._box.connect('button-press-event', () => Clutter.EVENT_STOP);
        this._box.set_pivot_point(0.5, 0);
        this._entry = new St.Entry({
            style_class: 'periphery-search-entry', hint_text: 'Search apps, books and courses', can_focus: true, x_expand: true,
            primary_icon: new St.Icon({icon_name: 'system-search-symbolic', icon_size: 20}),
        });
        this._entry.clutter_text.connect('text-changed', () => this._update());
        this._entry.clutter_text.connect('key-press-event', (_actor, event) => this._onKey(event));
        this._results = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'periphery-search-results'});
        this._frame = new St.Widget({clip_to_allocation: true, height: 0, layout_manager: new Clutter.BinLayout()});
        this._frame.add_child(this._results);
        this._results.y_align = Clutter.ActorAlign.START;
        this._results.x_expand = true;
        this._box.add_child(this._entry);
        this._box.add_child(this._frame);
        this._cover.add_child(this._box);
        Main.layoutManager.addTopChrome(this._cover);
    }

    open() {
        if (this._grab || Main.modalCount > 0)
            return;
        this._library ??= loadLibrary();
        const {x, y, width, height} = Main.layoutManager.primaryMonitor;
        this._cover.set_position(x, y);
        this._cover.set_size(width, height);
        const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        const wide = Math.min(600 * scale, width - 40 * scale);
        this._box.set_width(wide);
        this._box.set_position(Math.round((width - wide) / 2), Math.round(height * 0.21));
        this._entry.text = '';
        this._cover.show();
        this._grab = Main.pushModal(this._cover, {actionMode: Shell.ActionMode.POPUP});
        this._entry.grab_key_focus();
        this._move(0.93, 1, 460);
    }

    _move(from, to, duration, done) {
        this._stop?.();
        const start = this._box.opacity;
        this._stop = animate(this._box, {duration, curve: to === 1 ? undefined : SOFT, done, step: p => {
            this._box.set_scale(mix(from, to, p), mix(from, to, p));
            this._box.opacity = to === 1 ? Math.min(255, p * 3 * 255) : start * (1 - p);
        }});
    }

    close() {
        if (this._grab) {
            Main.popModal(this._grab);
            this._grab = null;
            this._move(1, 0.95, 220, () => this._cover.hide());
        }
        return Clutter.EVENT_STOP;
    }

    toggle() {
        if (this._grab)
            this.close();
        else
            this.open();
    }

    _find(text) {
        const system = Shell.AppSystem.get_default();
        const wanted = text.toLowerCase(), words = wanted.split(/\s+/);
        // Lower is better: the name starts with it, a word in it does, it is in there, only its keywords match.
        const rank = title => {
            const at = title.toLowerCase().indexOf(wanted);
            return at === 0 ? 0 : at < 0 ? 3 : /\W/.test(title[at - 1]) ? 1 : 2;
        };
        const apps = Shell.AppSystem.search(text).flat().map(id => system.lookup_app(id))
            .filter(app => app?.get_app_info().should_show())
            .map(app => ({title: app.get_name(), kind: 'App', icon: app.get_icon(), run: () => app.activate()}));
        const items = this._library.filter(item => words.every(word => item.words.includes(word)))
            .map(({title, kind, url}) => ({title, kind, icon: new Gio.ThemedIcon({name: 'periphery-library'}),
                run: () => Gio.AppInfo.launch_default_for_uri(url, global.create_app_launch_context(0, -1))}));
        return [...apps, ...items].map(result => ({...result, rank: rank(result.title)}))
            .sort((a, b) => a.rank - b.rank).slice(0, MAX_RESULTS);
    }

    _update() {
        const text = this._entry.text.trim();
        this._results.destroy_all_children();
        this._rows = (text ? this._find(text) : []).map((result, index) => {
            const row = new St.BoxLayout({style_class: 'periphery-search-row', reactive: true, track_hover: true});
            row.add_child(new St.Icon({gicon: result.icon, icon_size: 32}));
            const label = new St.Label({text: result.title, x_expand: true, y_align: Clutter.ActorAlign.CENTER});
            label.clutter_text.ellipsize = Pango.EllipsizeMode.END;
            row.add_child(label);
            row.add_child(new St.Label({text: result.kind, style_class: 'periphery-search-kind', y_align: Clutter.ActorAlign.CENTER}));
            row.connect('motion-event', () => this._select(index));
            row.connect('button-release-event', () => this._run(index));
            this._results.add_child(row);
            return {row, run: result.run};
        });
        if (text && !this._rows.length)
            this._results.add_child(new St.Label({text: 'Nothing on this computer has that name.', style_class: 'periphery-search-none'}));
        this._select(0);

        const from = this._frame.height;
        const to = text ? this._results.get_preferred_height(this._box.width)[1] : 0;
        this._stopFrame?.();
        this._stopFrame = animate(this._frame, {duration: 380, curve: SOFT, step: p => (this._frame.height = mix(from, to, p))});
    }

    _select(index) {
        this._rows[this._selected]?.row.remove_style_pseudo_class('selected');
        this._selected = index;
        this._rows[index]?.row.add_style_pseudo_class('selected');
    }

    _run(index) {
        const result = this._rows[index];
        this.close();
        result?.run();
        return Clutter.EVENT_STOP;
    }

    _onKey(event) {
        const key = event.get_key_symbol(), count = this._rows.length;
        if (key === Clutter.KEY_Escape)
            return this.close();
        if (key === Clutter.KEY_Return || key === Clutter.KEY_KP_Enter)
            return count ? this._run(this._selected) : Clutter.EVENT_STOP;
        if (count && (key === Clutter.KEY_Down || key === Clutter.KEY_Up)) {
            this._select((this._selected + (key === Clutter.KEY_Down ? 1 : -1) + count) % count);
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    destroy() {
        if (this._grab)
            Main.popModal(this._grab);
        this._stop?.();
        this._stopFrame?.();
        this._cover.destroy();
    }
}
