# Shared logging for the local macOS setup; never suppress the original exit code.
log_dir="$HOME/Library/Logs/workstation"
mkdir -p "$log_dir"
log_file="$(umask 077; mktemp "$log_dir/setup-$(date +%Y%m%d-%H%M%S)-XXXXXX")"
last_output="$(umask 077; mktemp "$log_dir/.last-output-XXXXXX")"
last_command=''

step() {
    current_step="$1"
    last_command=''
    : > "$last_output"
    printf '\n==> %s\n' "$current_step" | tee -a "$log_file"
}

run_logged() {
    printf -v last_command '%q ' "$@"
    printf '\nCommand: %s\n' "$last_command" >> "$log_file"
    "$@" 2>&1 | tee "$last_output" | tee -a "$log_file"
    local result="$?"
    if [ "$result" -eq 0 ]; then
        last_command=''
        : > "$last_output"
    fi
    return "$result"
}

report_failure() {
    local failure_code="$1"
    trap - ERR
    {
        printf '\n========== SETUP FAILED ==========\n'
        printf 'Step: %s\nExit code: %s\n' "$current_step" "$failure_code"
        printf 'Command: %s\n' "${last_command:-$2}"
        if [ -s "$last_output" ]; then
            printf '\nLast command output (up to 40 lines):\n'
            tail -n 40 "$last_output"
        fi
        printf '\nFull log: %s\n' "$log_file"
        printf 'Completed installations are retained. The same installer can be run again.\n'
        printf '==================================\n'
    } | tee -a "$log_file" >&2
    exit "$failure_code"
}

trap 'report_failure "$?" "$BASH_COMMAND"' ERR
trap 'rm -f "$last_output"' EXIT
printf 'Installation log: %s\n' "$log_file"
