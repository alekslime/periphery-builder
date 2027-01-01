// A Focus tile in Quick Settings.
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as QuickSettings from 'resource:///org/gnome/shell/ui/quickSettings.js';

// One enabled category per line. No file means everything is blocked.
const STATE_FILE = '/var/lib/periphery-focus/enabled';
const LISTS_DIR = '/usr/share/periphery-focus/lists';

function countLists() {
    const children = Gio.File.new_for_path(LISTS_DIR).enumerate_children(
        'standard::name', Gio.FileQueryInfoFlags.NONE, null);
    let count = 0;
    for (const info of children) {
        if (info.get_name().endsWith('.txt'))
            count++;
    }
    return count;
}

const Tile = GObject.registerClass(
class Tile extends QuickSettings.QuickToggle {
    _init() {
        super._init({title: 'Focus', iconName: 'periphery-focus-symbolic'});
        this._file = Gio.File.new_for_path(STATE_FILE);
        this._monitor = this._file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
        this._monitor.connectObject('changed', () => this._sync(), this);
        // Turning Focus off takes a reason and a minute, so the tile opens the app.
        this.connect('clicked', () => {
            Main.panel.closeQuickSettings();
            Shell.AppSystem.get_default().lookup_app('periphery-focus.desktop')?.activate();
        });
        this._sync();
    }

    _sync() {
        let on = 1, all = 1;
        try {
            all = countLists();
            const [, bytes] = this._file.load_contents(null);
            on = new TextDecoder().decode(bytes).split('\n').filter(l => l.trim()).length;
        } catch {
            on = all;
        }
        this.checked = on > 0;
        this.subtitle = on === 0 ? 'Off' : on < all ? 'Partly on' : 'AI blocked';
    }

    destroy() {
        this._monitor.cancel();
        super.destroy();
    }
});

export class FocusTile {
    constructor() {
        this._indicator = new QuickSettings.SystemIndicator();
        this._indicator.quickSettingsItems.push(new Tile());
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
    }

    destroy() {
        this._indicator.quickSettingsItems.forEach(item => item.destroy());
        this._indicator.destroy();
    }
}
