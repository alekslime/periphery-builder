// One spring for every movement, so the whole desktop feels the same.
import Clutter from 'gi://Clutter';
import St from 'gi://St';

// How far a spring has travelled at time t (0 to 1). Below 1, damping overshoots a little.
function springAt(t, damping, speed) {
    if (t >= 1)
        return 1;
    if (damping >= 1)
        return 1 - Math.exp(-speed * t) * (1 + speed * t);
    const wave = speed * Math.sqrt(1 - damping * damping);
    return 1 - Math.exp(-damping * speed * t) *
        (Math.cos(wave * t) + damping * speed / wave * Math.sin(wave * t));
}

export const BOUNCY = [0.78, 11];
export const SOFT = [1, 10];

// Calls step(progress) on every frame. Returns a function that stops the movement.
export function animate(actor, {duration = 460, delay = 0, curve = BOUNCY, step, done}) {
    if (!St.Settings.get().enable_animations) {
        step(1);
        done?.();
        return () => {};
    }
    const timeline = new Clutter.Timeline({actor, duration, delay});
    let stopped = false;
    const stop = () => {
        if (stopped)
            return;
        stopped = true;
        actor.disconnect(destroyId);
        timeline.stop();
    };
    const destroyId = actor.connect('destroy', () => {
        stopped = true;
        timeline.stop();
    });
    timeline.connect('new-frame', () => {
        if (!stopped)
            step(springAt(timeline.get_elapsed_time() / duration, ...curve));
    });
    timeline.connect('completed', () => {
        if (stopped)
            return;
        stop();
        step(1);
        done?.();
    });
    step(0);
    timeline.start();
    return stop;
}

export const mix = (from, to, progress) => from + (to - from) * progress;
