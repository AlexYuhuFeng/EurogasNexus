# Guards shared by the implementer launchers (sourced, not run).
#
# AGENTS rule 13: never two autonomous agents against one working tree. AGENTS rule 14: no push
# or merge unless a human authorises it. A launcher calls implementer_take_lock before it starts
# the child, and starts the child with "${IMPLEMENTER_NO_PUSH_ENV[@]}" in its environment and
# "${IMPLEMENTER_DENIED_TOOLS[@]}" on its command line.

# Take an exclusive lock on the working tree for the life of this process and its exec'd child.
# The lock file is in the worktree's own git directory, so two worktrees of one repository do not
# block each other. Exits 3 when another implementer holds it.
implementer_take_lock() {
  local top="$1" git_dir lock
  git_dir="$(cd "$top" && git rev-parse --absolute-git-dir)"
  lock="$git_dir/implementer.lock"
  exec 9>"$lock"
  if ! flock -n 9; then
    echo "refusing to start: another implementer is already working in $top (lock $lock held)." >&2
    echo "AGENTS rule 13: never run two autonomous agents against the same working tree." >&2
    exit 3
  fi
}

# Every push URL is rewritten to a transport that does not exist, so `git push` fails for any
# remote or path; fetch is unaffected. gh gets an empty configuration and no token.
_implementer_gh_dir="${TMPDIR:-/tmp}/implementer-no-gh-$$"
mkdir -p "$_implementer_gh_dir"
IMPLEMENTER_NO_PUSH_ENV=(
  GIT_CONFIG_COUNT=1
  "GIT_CONFIG_KEY_0=url.no-push-from-implementer:///.pushInsteadOf"
  GIT_CONFIG_VALUE_0=
  "GH_CONFIG_DIR=$_implementer_gh_dir"
)

# Claude Code deny rules: they hold with --dangerously-skip-permissions too.
IMPLEMENTER_DENIED_TOOLS=(
  --disallowedTools
  "Bash(git push:*)"
  "Bash(git push)"
  "Bash(gh pr merge:*)"
  "Bash(gh api:*)"
  "Bash(git config:*)"
)
