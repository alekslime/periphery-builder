// Light windows by day, dark ones by night, together with the desert.
// Changes only at the turn of the day, so a choice made in between is kept.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const SUNRISE = 7 * 60;             // desert-day.xml: dawn turns into day from 07:30
const SUNSET = 18 * 60 + 30;        // and golden light turns into dusk from 18:30
const CHECK_SECONDS = 60;

export class Daylight {
    constructor(settings) {
        this._settings = settings;
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._settings.connectObject('changed::follow-daylight', () => this._check(true), this);
        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, CHECK_SECONDS, () => {
            this._check();
            return GLib.SOURCE_CONTINUE;
        });
        this._check();
    }

    _check(force = false) {
        if (!this._settings.get_boolean('follow-daylight'))
            return;
        const now = GLib.DateTime.new_now_local();
        const minute = now.get_hour() * 60 + now.get_minute();
        const part = minute >= SUNRISE && minute < SUNSET ? 'day' : 'night';
        if (!force && part === this._settings.get_string('last-daylight'))
            return;
        this._settings.set_string('last-daylight', part);
        const day = part === 'day';
        this._interface.set_string('color-scheme', day ? 'prefer-light' : 'prefer-dark');
        this._interface.set_string('gtk-theme', day ? 'Yaru-sage' : 'Yaru-sage-dark');     // for GTK 3 apps
    }

    destroy() {
        GLib.source_remove(this._timer);
        this._settings.disconnectObject(this);
    }
}
