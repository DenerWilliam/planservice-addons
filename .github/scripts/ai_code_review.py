"""AI review of a pull request diff with Gemini.

Reads ``pr_diff.txt`` and the review rules in ``.github/ai-review-rules.md``,
asks Gemini for a structured verdict and writes it in a PR comment. It never
fails the check: the review is advisory.

``REVIEW_SCOPE`` says what the diff covers: ``full`` (the whole PR, when it is
opened or reopened) or ``push`` (only the commits of the last push). Each scope
keeps its own comment, updated on every new review of that scope.
"""

import json
import os
import sys
import urllib.error
import urllib.request

DIFF_FILE = "pr_diff.txt"
RULES_FILE = os.path.join(".github", "ai-review-rules.md")
MAX_DIFF_CHARS = 60000
# Hidden markers that identify the comment of each scope, to update it.
MARKERS = {
    "full": "<!-- ai-code-review -->",
    "push": "<!-- ai-code-review:push -->",
}

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "approved": {"type": "BOOLEAN"},
        "summary": {"type": "STRING"},
        "issues": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "severity": {
                        "type": "STRING",
                        "enum": ["critical", "important", "minor"],
                    },
                    "file": {"type": "STRING"},
                    "description": {"type": "STRING"},
                },
                "required": ["severity", "file", "description"],
            },
        },
    },
    "required": ["approved", "summary", "issues"],
}

SEVERITY_LABEL = {
    "critical": "🔴 crítico",
    "important": "🟠 importante",
    "minor": "🟡 menor",
}


def read_file(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def get_scope():
    scope = os.environ.get("REVIEW_SCOPE") or "full"
    return scope if scope in MARKERS else "full"


def build_prompt(diff, rules, truncated, scope):
    note = ""
    if scope == "push":
        note += (
            "\nATENÇÃO: este diff traz só os commits do último push de um PR já "
            "revisado. Funções, campos e arquivos que não aparecem aqui já existem; "
            "não aponte como problema o que pode estar fora deste diff.\n"
        )
    if truncated:
        note += "\nATENÇÃO: o diff foi cortado por tamanho; avalie só o que aparece.\n"
    return f"""Você é um revisor sênior de módulos Odoo 18 no padrão da OCA.
Revise o git diff de um pull request seguindo as regras abaixo e responda em
português do Brasil.

Aponte apenas problemas reais e concretos: bugs de lógica, falhas de segurança,
quebras de regras do projeto e problemas evidentes de performance. Não comente
formatação, ordem de imports nem estilo: o pre-commit (ruff, prettier,
pylint-odoo) já cuida disso. Se não houver problemas relevantes, aprove.
Reprove ("approved": false) só quando houver ao menos um problema crítico ou
importante.

## Regras do projeto

{rules}
{note}
## Diff

{diff}
"""


def review(diff, rules, truncated, scope):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite",
        contents=build_prompt(diff, rules, truncated, scope),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RESPONSE_SCHEMA,
            temperature=0.2,
        ),
    )
    return json.loads(response.text)


def scope_title(scope):
    if scope == "push":
        return f"Revisão por IA do último push (`{short_range()}`)"
    return "Revisão por IA"


def short_range():
    """The commit range of the review with abbreviated hashes."""
    review_range = os.environ.get("REVIEW_RANGE", "")
    start, _sep, end = review_range.partition("..")
    return f"{start[:7]}..{end[:7]}" if end else review_range


def format_comment(result, truncated, model, scope):
    icon = "✅" if result.get("approved") else "⚠️"
    verdict = "sem problemas relevantes" if result.get("approved") else "atenção"
    lines = [
        MARKERS[scope],
        f"### {icon} {scope_title(scope)} ({verdict})",
        "",
        result.get("summary", "").strip(),
        "",
    ]
    issues = result.get("issues") or []
    if issues:
        lines.append("**Pontos de atenção:**")
        for issue in issues:
            label = SEVERITY_LABEL.get(issue.get("severity"), issue.get("severity"))
            file_name = issue.get("file") or "-"
            lines.append(f"- {label} `{file_name}`: {issue.get('description', '')}")
        lines.append("")
    if truncated:
        lines.append(
            f"_O diff passou de {MAX_DIFF_CHARS} caracteres e foi cortado; "
            "a revisão cobre só a parte inicial._"
        )
    lines.append(
        f"<sub>Modelo: {model}. Revisão consultiva: não bloqueia o merge.</sub>"
    )
    return "\n".join(lines)


def github_request(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read()
    return json.loads(body) if body else None


def upsert_comment(body, marker):
    """Update the PR comment that has the marker, or create it if there is none."""
    base = f"https://api.github.com/repos/{os.environ['REPO']}"
    comments_url = f"{base}/issues/{os.environ['PR_NUMBER']}/comments"
    page = 1
    while True:
        comments = github_request("GET", f"{comments_url}?per_page=100&page={page}")
        for comment in comments:
            if marker in (comment.get("body") or ""):
                github_request(
                    "PATCH",
                    f"{base}/issues/comments/{comment['id']}",
                    {"body": body},
                )
                return
        if len(comments) < 100:
            break
        page += 1
    github_request("POST", comments_url, {"body": body})


def main():
    diff = read_file(DIFF_FILE)
    if not diff.strip():
        print("Diff vazio depois dos filtros: nada a revisar.")
        return 0
    if not os.environ.get("GEMINI_API_KEY"):
        print("::warning::GEMINI_API_KEY não configurada: revisão por IA pulada.")
        return 0

    truncated = len(diff) > MAX_DIFF_CHARS
    diff = diff[:MAX_DIFF_CHARS]
    rules = read_file(RULES_FILE) or "(sem regras específicas)"
    model = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    scope = get_scope()
    print(f"Escopo da revisão: {scope} ({os.environ.get('REVIEW_RANGE', '')})")

    try:
        result = review(diff, rules, truncated, scope)
    except Exception as error:  # pylint: disable=broad-except
        print(f"::warning::Falha na revisão por IA: {error}")
        body = (
            f"{MARKERS[scope]}\n### ⚠️ {scope_title(scope)} indisponível\n\n"
            f"Não foi possível revisar este push: `{type(error).__name__}`. "
            "Veja o log do job."
        )
    else:
        body = format_comment(result, truncated, model, scope)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    try:
        upsert_comment(body, MARKERS[scope])
    except urllib.error.URLError as error:
        print(f"::warning::Não foi possível comentar no PR: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
