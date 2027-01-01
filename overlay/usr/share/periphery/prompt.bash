# Periphery prompt: folder, git branch, and a sand arrow that turns red after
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
