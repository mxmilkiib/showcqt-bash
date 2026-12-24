# Source from Bash or from Zsh after compinit.
if [[ -n ${ZSH_VERSION:-} ]]; then
    autoload -Uz bashcompinit
    bashcompinit
fi

_showcqt_complete() {
    local current=${COMP_WORDS[COMP_CWORD]} previous=${COMP_WORDS[COMP_CWORD-1]}
    local choices candidate
    case "$previous" in
        --profile)
            choices="garage studio waterfall waterfall-detail phosphor"
            local config="${XDG_CONFIG_HOME:-$HOME/.config}/showcqt-encode"
            if [[ -d $config ]]; then
                while IFS= read -r candidate; do
                    [[ $candidate == *.conf ]] && choices+=" ${candidate%.conf}"
                done < <(command ls -1 "$config")
            fi ;;
        --analysis) choices="classic fast bass detail" ;;
        --quality) choices="preview draft good high best" ;;
        --res) choices="hd qhd uhd square" ;;
        --axis) choices="auto notes hz off" ;;
        --temperament) choices="equal just pythagorean" ;;
        --window) choices="classic adaptive" ;;
        --weighting) choices="legacy flat" ;;
        --palette) choices="original tide ember neon" ;;
        --depth) choices="8 10" ;;
        --audio) choices="aac flac" ;;
        --stereo) choices="mix overlay split" ;;
        --preset) choices="ultrafast superfast veryfast faster fast medium slow slower veryslow placebo" ;;
        *)
            [[ $current == -* ]] || return 0
            choices="--help --output -o -h $("$1" --help | awk '/^  --/ && !seen[$1]++ {print $1}')" ;;
    esac
    COMPREPLY=()
    while IFS= read -r candidate; do
        [[ $candidate == "$current"* ]] && COMPREPLY+=("$candidate")
    done < <(printf '%s\n' "$choices" | tr ' ' '\n')
    return 0
}
complete -o default -F _showcqt_complete showcqt-encode
