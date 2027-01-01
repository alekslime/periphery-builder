#!/usr/bin/env python3
"""
Periphery's installer, the part that does the work. Runs as root in the live session.

    engine.py probe      prints the disks that can be used, as JSON
    engine.py install    reads the choices as JSON from standard input and installs

Progress goes to standard output, one JSON object per line. Everything else goes
to LOG. Passwords come in through standard input only, and are never written down.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

LOG = Path("/var/log/periphery-installer.log")
TARGET = Path("/target")
IMAGE = Path("/cdrom/casper/filesystem.squashfs")
CRYPT = "periphery-root"
MIB, GIB = 1024 ** 2, 1024 ** 3
NEEDED = 20 * GIB               # the smallest disk, or space on a disk, to install on
ESP_SIZE, BOOT_SIZE = 512 * MIB, 2 * GIB
ESP = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
LINUX = "0FC63DAF-8483-4772-8E79-3D69D8477DE4"
BIOS_BOOT = "21686148-6449-6E6F-744E-656564454649"
GROUPS = ["adm", "cdrom", "dip", "lpadmin", "plugdev", "sudo"]
# These keyboards can't type a user name or most passwords, so they get a US one next to them.
NOT_LATIN = {"af", "am", "ara", "bd", "bg", "bt", "by", "et", "ge", "gr", "il", "in", "iq", "ir", "kg", "kh", "kr", "kz",
             "la", "lk", "ma", "mk", "mm", "mn", "mv", "np", "pk", "rs", "ru", "sy", "th", "tj", "ua"}


class Problem(Exception):
    """Something the student should read."""


# ---------- Decisions. Nothing here touches a disk. ----------

def gaps(table):
    """Free areas of a GPT disk as (first byte, size), from `sfdisk --json`."""
    sector, found = table.get("sectorsize", 512), []
    at = table["firstlba"]
    for part in sorted(table.get("partitions", []), key=lambda p: p["start"]) + [{"start": table["lastlba"] + 1, "size": 0}]:
        # Partitions start and end on whole MiB.
        first = -(-at * sector // MIB) * MIB
        last = part["start"] * sector // MIB * MIB
        if last > first:
            found.append((first, last - first))
        at = max(at, part["start"] + part["size"])
    return found


def shrunk(size, smallest):
    """The new size for a Windows partition: it gives away half its free space, but at least what Periphery needs.

    None if Windows would be left without room to breathe.
    """
    smallest = int(smallest * 1.1) + 2 * GIB
    new = min((size + smallest) // 2, size - NEEDED - 2 * MIB) // MIB * MIB
    return new if new >= smallest else None


def layout(uefi, encrypt, first, size, esp_exists=False):
    """New partitions as [(use, first byte, size, type)], inside one free area."""
    parts = []
    if not esp_exists:
        parts.append(("esp", ESP_SIZE, ESP) if uefi else ("bios", MIB, BIOS_BOOT))
    if encrypt:
        parts.append(("boot", BOOT_SIZE, LINUX))    # GRUB reads the kernel from here
    parts.append(("root", size - sum(p[1] for p in parts), LINUX))
    result, at = [], first
    for use, length, kind in parts:
        result.append((use, at, length, kind))
        at += length
    if parts[-1][1] < NEEDED - BOOT_SIZE - ESP_SIZE:
        raise Problem("There is not enough room on this disk.")
    return result


def check(choices):
    """Refuses choices the window should never have sent."""
    account = choices["account"]
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", account["user"]):
        raise Problem("That user name can't be used.")
    if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", choices["hostname"]):
        raise Problem("That computer name can't be used.")
    if re.search(r"[:,=\n]", account["name"]):
        raise Problem("A name can't contain : , or =")
    for secret in (account["password"], choices.get("passphrase") or "x"):
        if not secret or "\n" in secret:
            raise Problem("That password can't be used.")
    if not re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?(\.UTF-8)?(@[a-z]+)?", choices["locale"]):
        raise Problem("Unknown language.")
    if not re.fullmatch(r"[A-Za-z0-9_+/-]+", choices["timezone"]) or not Path("/usr/share/zoneinfo", choices["timezone"]).is_file():
        raise Problem("Unknown time zone.")
    if not re.fullmatch(r"[a-z]+(\+[A-Za-z0-9_-]+)?", choices["keyboard"]):
        raise Problem("Unknown keyboard.")


def keyboard_file(choice):
    layout_name, _plus, variant = choice.partition("+")
    if layout_name in NOT_LATIN:
        layout_name, variant = f"us,{layout_name}", f",{variant}"
    return f'XKBMODEL="pc105"\nXKBLAYOUT="{layout_name}"\nXKBVARIANT="{variant}"\nXKBOPTIONS=""\nBACKSPACE="guess"\n'


def language_packs(locale):
    language = locale.split("_")[0]
    if language == "en":
        return []
    if language == "zh":
        language = "zh-hans" if locale.startswith(("zh_CN", "zh_SG")) else "zh-hant"
    return [f"language-pack-{language}", f"language-pack-gnome-{language}"]


# ---------- Running things ----------

def log(text):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {text}\n")


def say(**message):
    print(json.dumps(message), flush=True)


def run(*command, secret=None, feed=None, okay=(0,), timeout=900):
    """Runs a command and returns its output. `secret` is sent to it but not logged."""
    command = [str(c) for c in command]
    log("$ " + " ".join(command) + (f"  <<< {feed!r}" if feed else ""))
    done = subprocess.run(command, input=secret if secret is not None else feed or "", text=True, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "LC_ALL": "C.UTF-8"})
    if done.stdout.strip():
        log(done.stdout.strip()[-6000:])
    if okay is not None and done.returncode not in okay:
        raise RuntimeError(f"{command[0]} failed with code {done.returncode}")
    return done.stdout


def inside(*command, **kwargs):
    """Runs a command in the new system."""
    return run("chroot", TARGET, "/usr/bin/env", "-i", "PATH=/usr/sbin:/usr/bin:/sbin:/bin", "HOME=/root", "LC_ALL=C.UTF-8",
               "DEBIAN_FRONTEND=noninteractive", *command, **kwargs)


def table_of(disk):
    """The partition table, or None for a disk without one."""
    done = subprocess.run(["sfdisk", "--json", disk], capture_output=True, text=True)
    return json.loads(done.stdout)["partitiontable"] if done.returncode == 0 else None


def is_uefi():
    return Path("/sys/firmware/efi").exists()


# ---------- Looking ----------

def lsblk():
    fields = "NAME,PATH,SIZE,MODEL,VENDOR,SERIAL,TYPE,RO,TRAN,FSTYPE,PARTTYPE,MOUNTPOINTS,LABEL,START"
    return json.loads(run("lsblk", "-J", "-b", "-o", fields))["blockdevices"]


def everything_on(device):
    yield device
    for child in device.get("children", []):
        yield from everything_on(child)


def room_beside(disk):
    """How to keep what is on a disk: ({"first", "size", ...}, "") or (None, why not)."""
    table = table_of(disk["path"])
    if not table or not table.get("partitions"):
        return None, ""
    if not is_uefi() or table["label"] != "gpt" or not any(p["type"].upper() == ESP for p in table["partitions"]):
        return None, "This disk uses an older layout. To keep what is on it, choose the partitions yourself."
    first, size = max(gaps(table), key=lambda g: g[1], default=(0, 0))
    windows = [p for p in disk.get("children", []) if p["fstype"] == "ntfs"]
    what = "Windows" if windows or any(p["fstype"] == "BitLocker" for p in disk.get("children", [])) else "the other system"
    if size >= NEEDED:
        return {"first": first, "size": size, "keeps": what}, ""
    if not windows:
        return None, ("Windows has locked this disk with BitLocker. Shrink its drive in Windows first, and the free "
                      "space can be used here." if what == "Windows" else "There is no free space next to what is on it.")
    part = max(windows, key=lambda p: p["size"])
    if any(part["mountpoints"]):
        return None, "The Windows drive is open. Eject it in Files and come back."
    answer = run("ntfsresize", "--info", "--no-progress-bar", part["path"], okay=None)
    smallest = re.search(r"resize at (\d+) bytes", answer)
    if not smallest:
        return None, "Windows was not fully shut down. Start it, choose Shut down while holding Shift, and come back."
    new = shrunk(part["size"], int(smallest[1]))
    if not new:
        return None, "Windows has too little free space to share this disk."
    return {"first": None, "size": part["size"] - new, "keeps": what, "shrink": part["path"], "to": new}, ""


def probe():
    disks = []
    for disk in lsblk():
        mounts = {m for d in everything_on(disk) for m in d["mountpoints"] if m}
        if disk["type"] != "disk" or disk["ro"] or disk["size"] < NEEDED or "/cdrom" in mounts:
            continue
        beside, why = room_beside(disk)
        name = " ".join((disk["model"] or "").split())
        disks.append({"path": disk["path"], "size": disk["size"], "serial": disk["serial"], "usb": disk["tran"] == "usb",
                      "name": name or ("USB Disk" if disk["tran"] == "usb" else "Disk"),
                      "empty": not disk.get("children") and not disk["fstype"], "beside": beside, "why": why})
    return disks


# ---------- Installing ----------

class Installer:
    def __init__(self, choices):
        check(choices)
        self.choices = choices
        self.uefi = is_uefi()
        self.encrypt = bool(choices.get("passphrase"))
        self.done = 0.0

    def step(self, text, done):
        log(f"== {text}")
        self.done = done
        say(step=text, done=done)

    def install(self):
        disk = next((d for d in probe() if d["path"] == self.choices["disk"]), None)
        # The same disk the student looked at, not one that took its name since.
        if not disk or (disk["size"], disk["serial"]) != (self.choices["size"], self.choices["serial"]):
            raise Problem("The disk you chose is gone. Nothing was changed.")
        if self.choices["keep"] and not disk["beside"]:
            raise Problem(f"{disk['why'] or 'There is no room left on this disk.'} Nothing was changed.")
        self.step("Preparing the disk", 0.0)
        parts = self.partition(disk)
        self.format(parts)
        self.step("Copying files", 0.03)
        self.copy()
        self.step("Setting up your account", 0.68)
        self.configure()
        self.step("Removing what only the installer needs", 0.72)
        self.clean()
        packs = language_packs(self.choices["locale"])
        if packs:
            self.step("Adding your language", 0.80)
            # Without internet the system is in English until the packs are added in Settings.
            inside("timeout", "90", "apt-get", "-q", "update", okay=None)
            for pack in packs:
                inside("apt-get", "-y", "-q", "install", pack, okay=None)
        self.step("Getting ready to start", 0.86)
        inside("update-initramfs", "-u", "-k", "all")
        self.step("Adding the start menu", 0.96)
        self.boot_loader()
        self.step("Finishing", 0.99)

    def partition(self, disk):
        path, beside = disk["path"], disk["beside"]
        for device in everything_on(next(d for d in lsblk() if d["path"] == path)):
            for mount in filter(None, device["mountpoints"]):
                run(*(("swapoff", device["path"]) if mount == "[SWAP]" else ("umount", mount)))
        before = set()
        esp = None
        if self.choices["keep"]:
            if "shrink" in beside:
                self.shrink(path, beside["shrink"], beside["to"])
            table = table_of(path)
            first, size = max(gaps(table), key=lambda g: g[1])
            before = {p["node"] for p in table["partitions"]}
            esp = next(p["node"] for p in table["partitions"] if p["type"].upper() == ESP)
            head, options = "", ["--append"]
        else:
            # Room for the partition table at both ends.
            first, size = MIB, disk["size"] // MIB * MIB - 2 * MIB
            head, options = "label: gpt\n", []
        plan = layout(self.uefi, self.encrypt, first, size, esp_exists=bool(esp))
        sector = (table_of(path) or {}).get("sectorsize") or int(run("blockdev", "--getss", path))
        script = head + "".join(f"start={at // sector}, size={length // sector}, type={kind}\n" for _u, at, length, kind in plan)
        run("sfdisk", "--wipe", "always" if not before else "never", "--wipe-partitions", "always", *options, path, feed=script)
        run("udevadm", "settle")
        starts = {p["start"] * sector: p["node"] for p in table_of(path)["partitions"] if p["node"] not in before}
        parts = {use: starts[at] for use, at, _length, _kind in plan}
        for node in parts.values():
            for _try in range(50):
                if Path(node).exists():
                    break
                time.sleep(0.1)
        if esp:
            parts["old_esp"] = esp
        self.disk = path
        return parts

    def shrink(self, disk, part, size):
        """Makes a Windows partition smaller: first the files in it, then its border."""
        self.step("Making room next to Windows", 0.01)
        run("ntfsresize", "--no-action", "--no-progress-bar", "--size", size, part)
        run("ntfsresize", "--force", "--no-progress-bar", "--size", size, part, feed="y\n", timeout=4 * 3600)
        table = table_of(disk)
        index, entry = next((i, p) for i, p in enumerate(table["partitions"]) if p["node"] == part)
        number = re.search(r"(\d+)$", entry["node"])[1]
        log(f"partition {index} is {entry}")
        run("sfdisk", "--no-reread", "--force", "-N", number, disk,
            feed=f"start={entry['start']}, size={size // table.get('sectorsize', 512)}\n")
        run("partprobe", disk)
        run("udevadm", "settle")

    def format(self, parts):
        # Mount where only this process can see it. Otherwise every service gets a copy and keeps the disk busy.
        os.unshare(os.CLONE_NEWNS)
        run("mount", "--make-rprivate", "/")
        root = parts["root"]
        if self.encrypt:
            run("cryptsetup", "luksFormat", "--type", "luks2", "--batch-mode", "--key-file", "-", root, secret=self.choices["passphrase"])
            run("cryptsetup", "open", "--key-file", "-", "--allow-discards", "--persistent", root, CRYPT, secret=self.choices["passphrase"])
            self.luks, root = root, f"/dev/mapper/{CRYPT}"
        run("mkfs.ext4", "-q", "-F", "-L", "periphery", root)
        TARGET.mkdir(exist_ok=True)
        run("mount", root, TARGET)
        self.mounts = [(root, "/", "ext4", "errors=remount-ro", 1)]
        if "boot" in parts:
            run("mkfs.ext4", "-q", "-F", "-L", "boot", parts["boot"])
            self.mounts.append((parts["boot"], "/boot", "ext4", "defaults", 2))
        if "esp" in parts:
            run("mkfs.vfat", "-F", "32", "-n", "EFI", parts["esp"])
        if self.uefi:
            self.mounts.append((parts.get("esp") or parts["old_esp"], "/boot/efi", "vfat", "umask=0077", 1))
        for device, where, *_rest in self.mounts[1:]:
            (TARGET / where[1:]).mkdir(parents=True, exist_ok=True)
            run("mount", device, TARGET / where[1:])

    def copy(self):
        log(f"$ unsquashfs {IMAGE}")
        with LOG.open("a") as errors:
            work = subprocess.Popen(["unsquashfs", "-percentage", "-no-exit-code", "-f", "-d", str(TARGET), str(IMAGE)],
                                    stdout=subprocess.PIPE, stderr=errors, text=True)
            for line in work.stdout:
                if line.strip().isdigit():
                    say(step="Copying files", done=round(0.03 + 0.65 * int(line) / 100, 3))
        if work.wait() or not (TARGET / "usr/bin/gnome-shell").exists():
            raise Problem("The files could not be copied. The USB stick may be damaged: write it again and retry.")

    def configure(self):
        etc = TARGET / "etc"
        lines = ["# <file system> <mount point> <type> <options> <dump> <pass>"]
        for device, where, kind, options, order in self.mounts:
            uuid = run("blkid", "-s", "UUID", "-o", "value", device).strip()
            name = device if device.startswith("/dev/mapper/") else f"UUID={uuid}"
            lines.append(f"{name} {where} {kind} {options} 0 {order}")
        swap = TARGET / "swap.img"
        memory = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) * 1024
        run("fallocate", "-l", min(4 * GIB, max(GIB, memory // MIB * MIB)), swap)
        swap.chmod(0o600)
        run("mkswap", swap)
        lines.append("/swap.img none swap sw 0 0")
        (etc / "fstab").write_text("\n".join(lines) + "\n")
        if self.encrypt:
            uuid = run("blkid", "-s", "UUID", "-o", "value", self.luks).strip()
            (etc / "crypttab").write_text(f"{CRYPT} UUID={uuid} none luks,discard\n")

        for where in ("dev", "proc", "sys"):
            run("mount", "--rbind", f"/{where}", TARGET / where)
        run("mount", "-t", "tmpfs", "tmpfs", TARGET / "run")
        for where in ("run/udev", "run/systemd/resolve"):
            if Path("/", where).exists():
                (TARGET / where).mkdir(parents=True)
                run("mount", "--bind", f"/{where}", TARGET / where)

        choices = self.choices
        (etc / "hostname").write_text(choices["hostname"] + "\n")
        (etc / "machine-id").write_text("")
        inside("systemd-machine-id-setup")
        zone = etc / "localtime"
        zone.unlink(missing_ok=True)
        zone.symlink_to(f"/usr/share/zoneinfo/{choices['timezone']}")
        (etc / "timezone").write_text(choices["timezone"] + "\n")
        (etc / "default/keyboard").write_text(keyboard_file(choices["keyboard"]))
        inside("setupcon", "--save-only", okay=None)
        wanted = {"en_US.UTF-8", choices["locale"]}
        known = [line.lstrip("# ") for line in (etc / "locale.gen").read_text().splitlines()]
        with (etc / "locale.gen").open("a") as f:
            f.writelines(line + "\n" for line in known if line.split(" ")[0] in wanted)
        inside("locale-gen")
        (etc / "default/locale").write_text(f"LANG={choices['locale']}\n")

        account = choices["account"]
        present = {line.split(":")[0] for line in (etc / "group").read_text().splitlines()}
        inside("useradd", "--create-home", "--shell", "/bin/bash", "--comment", account["name"],
               "--groups", ",".join(g for g in GROUPS if g in present), account["user"])
        inside("chpasswd", secret=f"{account['user']}:{account['password']}\n")

    def clean(self):
        inside("apt-get", "-y", "-q", "--purge", "remove", "calamares", "calamares-data", "calamares-settings-ubuntu-common",
               "calamares-settings-ubuntu-common-data", "casper", okay=None)
        inside("/usr/libexec/periphery-finish-install")

    def boot_loader(self):
        if self.choices["keep"]:
            folder = TARGET / "etc/default/grub.d"
            (folder / "zz-other-systems.cfg").write_text(
                "# Another system is on this computer, so the start menu shows itself.\n"
                "GRUB_DISABLE_OS_PROBER=false\nGRUB_TIMEOUT_STYLE=menu\nGRUB_TIMEOUT=6\n")
        if self.uefi:
            command = ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=ubuntu", "--recheck"]
            if self.choices["keep"]:
                command.append("--no-extra-removable")      # that file belongs to the other system
            try:
                inside(*command)
            except RuntimeError:
                # Some computers refuse new boot entries. They start the standard file instead.
                inside(*(c for c in command if c != "--no-extra-removable"), "--no-nvram")
        else:
            inside("grub-install", "--target=i386-pc", "--recheck", self.disk)
        inside("update-grub")

    def close(self):
        """Lets go of the disk, whatever happened."""
        if TARGET.is_mount():
            folder = TARGET / "var/log/installer"
            if (TARGET / "var/log").is_dir():
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copy(LOG, folder / "periphery.log")
                (folder / "periphery.log").chmod(0o600)
            run("sync")
            for _try in range(3):
                run("umount", "-R", TARGET, okay=None)
                if not TARGET.is_mount():
                    break
                time.sleep(1)
            else:
                run("umount", "-R", "-l", TARGET, okay=None)
        if Path(f"/dev/mapper/{CRYPT}").exists():
            run("cryptsetup", "close", CRYPT, okay=None)


def install():
    installer = None
    try:
        choices = json.loads(sys.stdin.read())
        installer = Installer(choices)
        installer.close()       # leftovers of an attempt that stopped halfway
        installer.install()
    except Problem as problem:
        log(f"stopped: {problem}")
        say(problem=str(problem))
        return 1
    except Exception as error:  # noqa: BLE001 - every failure must reach the window
        log(f"stopped: {type(error).__name__}: {error}")
        say(problem="Something went wrong while installing.", detail=str(error))
        return 1
    finally:
        if installer:
            installer.close()
    say(step="Done", done=1.0)
    return 0


def main():
    if os.geteuid():
        sys.exit("Run this as root, in the live session.")
    LOG.touch(mode=0o644)
    if sys.argv[1:] == ["probe"]:
        print(json.dumps({"disks": probe(), "uefi": is_uefi()}))
        return 0
    if sys.argv[1:] == ["install"]:
        if not IMAGE.exists():
            sys.exit("This only works in the live session.")
        return install()
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
