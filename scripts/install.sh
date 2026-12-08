#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"

CUSTOM_TARGET=""
BOOTSTRAP_VENV=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      if [[ $# -lt 2 ]]; then
        echo "Error: --target requires a directory argument." >&2
        exit 1
      fi
      CUSTOM_TARGET="$2"
      shift 2
      ;;
    --no-bootstrap)
      BOOTSTRAP_VENV=0
      shift
      ;;
    -h|--help)
      echo "Usage: ./scripts/install.sh [--target <skills-dir>] [--no-bootstrap]"
      echo "Links all skills/* into ~/.claude/skills and ~/.gemini/config/skills (or --target)."
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

TARGETS=()
if [[ -n "${CUSTOM_TARGET}" ]]; then
  TARGETS+=("${CUSTOM_TARGET}")
else
  TARGETS+=("${HOME}/.claude/skills" "${HOME}/.gemini/config/skills")
fi

for target_dir in "${TARGETS[@]}"; do
  mkdir -p "${target_dir}"
  for skill_path in "${SKILLS_SRC}"/*; do
    [[ -d "${skill_path}" && -f "${skill_path}/SKILL.md" ]] || continue
    skill_name="$(basename "${skill_path}")"
    ln -sfn "${skill_path}" "${target_dir}/${skill_name}"
    echo "Linked ${skill_name} -> ${target_dir}/${skill_name}"
  done
done

if [[ "${BOOTSTRAP_VENV}" -eq 1 ]]; then
  for skill_path in "${SKILLS_SRC}"/*; do
    if [[ -f "${skill_path}/requirements.txt" && ! -x "${skill_path}/.venv/bin/python" ]]; then
      echo "Bootstrapping Python .venv for $(basename "${skill_path}")..."
      python3 -m venv "${skill_path}/.venv"
      "${skill_path}/.venv/bin/pip" install --upgrade pip -q
      "${skill_path}/.venv/bin/pip" install -r "${skill_path}/requirements.txt" -q
    fi
  done
fi

echo "Done! Installed skills from ${SKILLS_SRC}."
