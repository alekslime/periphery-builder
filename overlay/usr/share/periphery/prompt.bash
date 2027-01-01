# Periphery prompt: folder, git branch, and a gold arrow that turns red after
# a command fails. Loaded from ~/.bash_aliases; delete that line to go back.
__periphery_ps1() {
    local status=$? arrow='\[\e[33m\]' branch
    [ "$status" -eq 0 ] || arrow="\[\e[31m\]$status "
    branch="$(git symbolic-ref --quiet --short HEAD 2>/dev/null)"
    # Kept in a variable that PS1 expands once, so a branch name can't run code.
    __periphery_branch="${branch:+  $branch}"
    PS1="\n\[\e[1;32m\]\w\[\e[0;90m\]\${__periphery_branch}\n${arrow}❯\[\e[0m\] "
}
PROMPT_COMMAND=__periphery_ps1

# Ptyxis 50 can open its first window before it has loaded the Periphery
# palette, and then keeps its default colours (fixed upstream after 50.1).
# Changing the setting makes it look again. Once per Ptyxis process, and only
# while the profile still uses the default palette.
__periphery_palette() {
    local profile="org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/${PTYXIS_PROFILE:-}/"
    local seen="${XDG_RUNTIME_DIR:-}/periphery-palette-$PPID"
    [ -t 1 ] && [ -n "${PTYXIS_PROFILE:-}" ] && [ -d "${XDG_RUNTIME_DIR:-}" ] && [ ! -e "$seen" ] || return
    : >"$seen"
    (
        sleep 0.5
        [ "$(gsettings get "$profile" palette)" = "'periphery'" ] || exit
        gsettings set "$profile" palette gnome
        gsettings reset "$profile" palette
    ) >/dev/null 2>&1 &
    disown
}
__periphery_palette
unset -f __periphery_palette
