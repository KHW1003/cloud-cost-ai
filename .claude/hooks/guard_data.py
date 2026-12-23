"""Claude Code 보안 훅: 원본 데이터·모델·비밀값을 Claude가 읽거나 내보내지 못하게 막는다.

사용법 (.claude/settings.json 에서 호출)
- PreToolUse  : 표준입력으로 훅 JSON을 받아 Bash/PowerShell/Read/Grep 호출을 검사한다.
                막을 때는 permissionDecision=deny, 사람 확인이 필요할 때는 ask 를 출력한다.
- SessionStart: 인자 'session' 으로 실행하면 .gitignore·git 커밋 훅 설정을 점검해 알려 준다.

한계: 명령 문자열을 검사하는 방식이라 모든 우회를 막지는 못한다. 사람 규칙이 최종 방어선이다.
"""
import json
import os
import re
import subprocess
import sys

PRIVATE_DIR = "_private"
SAMPLE_DIRS = ("samples/", "fixtures/")
DATA_EXT = re.compile(r"\.(csv|tsv|jsonl|ndjson|parquet|feather|xlsx|xls|joblib|pkl|pickle)$", re.I)

# 보호 경로를 언급해도 내용을 읽지 않는 명령 (목록 보기, git 상태 확인 등)
LIST_OK = re.compile(
    r"^(ls|dir|tree|du|gci|get-childitem|test-path|mkdir|md|new-item\s+-itemtype\s+directory"
    r"|git\s+status|git\s+check-ignore|git\s+rm\s+--cached|git\s+rm\s+-r\s+--cached|git\s+commit)\b",
    re.I,
)
SECRET_ECHO = re.compile(
    r"^(echo|printf|print|write-output|write-host)\b.*\$\{?(env:)?\w*(key|token|secret|passw)", re.I
)
PYTHON_RUN = re.compile(r"^(python3?|py|pythonw|ipython|jupyter|uv\s+run|poetry\s+run)\b", re.I)
PYTHON_SAFE = re.compile(r"-m\s+(pip|venv|ensurepip)\b|--version\b|\s-V\b", re.I)
ENV_DUMP = re.compile(r"^(env|printenv|set)\s*$|^printenv\b|^(gci|get-childitem|dir|ls)\s+env:", re.I)
GIT_FORCE_ADD = re.compile(r"^git\s+add\b.*\s(-f|--force)\b", re.I)
SEGMENT_SPLIT = re.compile(r"\|\||&&|;|\||\r?\n")
TOKEN = re.compile(r"""[^\s'"`()=<>,]+""")


def norm(path):
    return (path or "").replace("\\", "/").lower()


def is_env_file(token):
    name = norm(token).rstrip("/").split("/")[-1]
    return name == ".env" or (name.startswith(".env.") and not name.endswith(".example"))


def is_protected_path(path):
    p = norm(path)
    if not p:
        return False
    if f"/{PRIVATE_DIR}/" in f"/{p}/" or p.startswith(f"{PRIVATE_DIR}/") or p == PRIVATE_DIR:
        return True
    if is_env_file(p):
        return True
    if DATA_EXT.search(p.rstrip("/")) and not any(s in p for s in SAMPLE_DIRS):
        return True
    return False


def segment_touches_protected(seg):
    s = norm(seg)
    if f"{PRIVATE_DIR}" in s:
        return True
    return any(is_protected_path(t) for t in TOKEN.findall(seg))


def check_command(cmd):
    """Bash/PowerShell 명령을 검사해 (결정, 이유)를 돌려준다. 결정: deny / ask / None."""
    ask_reason = None
    for raw in SEGMENT_SPLIT.split(cmd or ""):
        seg = raw.strip()
        if not seg:
            continue
        if ENV_DUMP.search(seg) or SECRET_ECHO.search(seg):
            return "deny", "환경변수·비밀값 출력은 API 키가 노출될 수 있어 막았습니다."
        if GIT_FORCE_ADD.search(seg):
            return "deny", "git add -f/--force 는 .gitignore를 무시하고 원본·비밀값을 올릴 수 있어 막았습니다."
        if segment_touches_protected(seg):
            has_subst = "$(" in seg or "`" in seg
            if LIST_OK.search(seg) and not has_subst:
                continue
            return "deny", (
                "원본 데이터(_private/), 원본 형식 파일(csv·jsonl·parquet 등, samples/ 제외), .env 는 "
                "Claude가 읽거나 다룰 수 없습니다. 스키마나 samples/의 가짜 데이터로 작업하고, "
                "실제 데이터로는 사용자가 직접 실행한 뒤 집계 결과만 알려 주세요."
            )
        if PYTHON_RUN.search(seg) and not PYTHON_SAFE.search(seg):
            ask_reason = (
                "[데이터 보안 확인] 이 Python 실행이 원본 데이터(_private/)를 읽나요? "
                "그렇다면 출력이 Claude에 전달되니 거절하고 직접 실행하세요. "
                "samples/ 가짜 데이터만 쓰거나 집계값만 출력하면 허용해도 됩니다."
            )
    if ask_reason:
        return "ask", ask_reason
    return None, None


def check_tool(tool, tin):
    if tool in ("Bash", "PowerShell"):
        return check_command(tin.get("command", ""))
    if tool == "Read":
        if is_protected_path(tin.get("file_path", "")):
            return "deny", "원본 데이터·모델·.env 파일은 Claude가 읽을 수 없습니다. 스키마 문서나 samples/를 이용하세요."
    if tool == "Grep":
        for key in ("path", "glob"):
            v = tin.get(key) or ""
            if PRIVATE_DIR in norm(v) or is_protected_path(v) or DATA_EXT.search(norm(v).replace("*", "x")):
                if not any(s in norm(v) for s in SAMPLE_DIRS):
                    return "deny", "원본 데이터 폴더·파일 안을 검색할 수 없습니다. samples/ 나 코드 폴더를 검색하세요."
    return None, None


def emit(decision, reason):
    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }
    sys.stdout.write(json.dumps(out, ensure_ascii=True))


def pre_tool_use():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        decision, reason = check_tool(data.get("tool_name", ""), data.get("tool_input") or {})
    except Exception as exc:  # 훅이 깨지면 안전한 쪽(차단)으로
        decision, reason = "deny", f"보안 훅 오류로 차단했습니다: {exc!r}"
    if decision:
        emit(decision, reason)


def session_start():
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    problems = []
    try:
        with open(os.path.join(root, ".gitignore"), encoding="utf-8") as f:
            lines = {ln.strip() for ln in f}
    except OSError:
        lines = set()
    if not ({"_private/", "/_private/", "_private"} & lines):
        problems.append(".gitignore에 `_private/`가 없습니다")
    if ".env" not in lines:
        problems.append(".gitignore에 `.env`가 없습니다")
    if not os.path.exists(os.path.join(root, ".git")):
        problems.append("아직 Git 저장소가 아닙니다. git init(또는 clone) 후 `git config core.hooksPath .githooks`를 실행해야 커밋 차단이 켜집니다")
    else:
        try:
            hp = subprocess.run(["git", "-C", root, "config", "core.hooksPath"],
                                capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:
            hp = ""
        if hp != ".githooks":
            problems.append("git 커밋 차단 훅이 꺼져 있습니다 (git config core.hooksPath .githooks 필요)")
    if not problems:
        return
    msg = "[데이터 보안 점검] " + " / ".join(problems)
    out = {
        "systemMessage": msg,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": msg + ". 작업 전에 사용자에게 알리고 고치기를 제안하세요.",
        },
    }
    sys.stdout.write(json.dumps(out, ensure_ascii=True))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "session":
        session_start()
    else:
        pre_tool_use()
