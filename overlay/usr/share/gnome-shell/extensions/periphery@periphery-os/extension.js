// Periphery's desktop. Each part lives in its own file in modules/.
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import {Corner} from './modules/corner.js';
import {Daylight} from './modules/daylight.js';
import {Dock} from './modules/dock.js';
import {FocusTile} from './modules/focusTile.js';
import {Search} from './modules/search.js';
import {TopBar} from './modules/topBar.js';

export default class PeripheryExtension extends Extension {
    enable() {
        const settings = this.getSettings('org.periphery.shell');
        this._parts = [];
        // One broken part must not take the rest of the desktop with it.
        const add = create => {
            try {
                const part = create();
                this._parts.push(part);
                return part;
            } catch (error) {
                logError(error, 'Periphery: one part of the desktop did not start');
                return null;
            }
        };
        add(() => new Daylight(settings));
        const search = add(() => new Search());
        const corner = add(() => new Corner());
        add(() => new TopBar(() => search?.toggle()));
        add(() => new FocusTile());
        add(() => new Dock());

        const mode = Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP;
        for (const [key, part] of [['toggle-search', search], ['toggle-corner', corner]]) {
            if (part)
                Main.wm.addKeybinding(key, settings, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, mode, () => part.toggle());
        }
    }

    disable() {
        Main.wm.removeKeybinding('toggle-search');
        Main.wm.removeKeybinding('toggle-corner');
        for (const part of this._parts.reverse())
            part.destroy();
        this._parts = null;
    }
}
