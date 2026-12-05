#!/usr/bin/env bash
# Proves the implementer launchers' guards without running a real agent: a stub `claude` on
# PATH stands in for the child. Run by tests/security/test_implementer_guard.py.
#
#   1. a second launcher against the same working tree refuses while the first runs (rule 13);
#   2. `git push` inside the child's environment fails and the remote is unchanged (rule 14);
#   3. the child is started with the push/merge deny rules.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
scratch="$(mktemp -d)"
# On any exit, release a stub child still waiting so no process outlives the test.
trap 'touch "$scratch/release" 2>/dev/null; sleep 0.3; rm -rf "$scratch"' EXIT

git init -q --bare "$scratch/remote.git"
git clone -q "$scratch/remote.git" "$scratch/work" 2>/dev/null
git -C "$scratch/work" -c user.email=t@example.invalid -c user.name=t commit -q --allow-empty -m first
git -C "$scratch/work" push -q origin HEAD:refs/heads/main
before="$(git -C "$scratch/remote.git" rev-parse refs/heads/main)"
git -C "$scratch/work" -c user.email=t@example.invalid -c user.name=t commit -q --allow-empty -m second

mkdir -p "$scratch/bin" "$scratch/keys"
printf 'DEEPSEEK_API_KEY=stub\nANTHROPIC_CONSOLE_API_KEY=stub\n' >"$scratch/keys/env"
printf 'stub task\n' >"$scratch/task.txt"
cat >"$scratch/bin/claude" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$@" >"$scratch/args"
if git push origin HEAD:refs/heads/main >"$scratch/push.log" 2>&1; then echo pushed >"$scratch/push"; else echo refused >"$scratch/push"; fi
touch "$scratch/started"
while [ ! -e "$scratch/release" ]; do sleep 0.1; done
EOF
chmod +x "$scratch/bin/claude"

fail() { echo "FAIL: $*" >&2; exit 1; }

for launcher in deepseek_implementer.sh claude_implementer.sh; do
  rm -f "$scratch/started" "$scratch/release" "$scratch/push" "$scratch/args"
  PATH="$scratch/bin:$PATH" DEEPSEEK_ENV_FILE="$scratch/keys/env" \
    IMPLEMENTER_ENV_FILE="$scratch/keys/env" TMPDIR="$scratch" \
    bash "$here/$launcher" "$scratch/work" "$scratch/task.txt" >/dev/null 2>&1 &
  first=$!
  for _ in $(seq 100); do [ -e "$scratch/started" ] && break; sleep 0.1; done
  [ -e "$scratch/started" ] || fail "$launcher: the stub child never started"

  # Bounded: without the lock the second start would run its own stub child and wait.
  set +e
  PATH="$scratch/bin:$PATH" DEEPSEEK_ENV_FILE="$scratch/keys/env" \
    IMPLEMENTER_ENV_FILE="$scratch/keys/env" TMPDIR="$scratch" \
    timeout 10 bash "$here/$launcher" "$scratch/work" "$scratch/task.txt" >"$scratch/second.log" 2>&1
  second=$?
  set -e
  touch "$scratch/release"
  wait "$first"

  [ "$second" -eq 3 ] || fail "$launcher: a second start returned $second, expected the lock refusal (3)"
  grep -q "another implementer is already working" "$scratch/second.log" \
    || fail "$launcher: the refusal does not say why"
  [ "$(cat "$scratch/push")" = refused ] || fail "$launcher: git push succeeded inside the child"
  [ "$(git -C "$scratch/remote.git" rev-parse refs/heads/main)" = "$before" ] \
    || fail "$launcher: the remote moved"
  grep -qx -- "--disallowedTools" "$scratch/args" || fail "$launcher: no deny rules passed"
  grep -qx -- "Bash(git push:\*)" "$scratch/args" || fail "$launcher: git push is not denied"
  grep -qx -- "Bash(gh pr merge:\*)" "$scratch/args" || fail "$launcher: gh pr merge is not denied"
  echo "ok: $launcher"
done
