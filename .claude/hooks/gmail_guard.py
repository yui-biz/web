#!/usr/bin/env python3
"""PreToolUse / PostToolUse guard for Gmail connector tools.

Background: when a draft or mail is created through the Gmail connector with a
plain-text body, URLs in it (including a hand-typed signature) are rewritten
into "https://www.google.com/url?q=...&ust=..." redirect text. That reached
customers more than once. This hook blocks every call shape that causes it.
"""
import json
import sys

SIGNATURE_MARKERS = ["୨୧", "YUTA SAITO", "03-6441-0931", "飯田橋ハイタウン"]
CREATE_TOOLS = {
    "mcp__Gmail__create_draft",
    "mcp__Gmail__send_message",
    "mcp__Gmail__reply",
    "mcp__Gmail__forward",
}


def deny(reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "[gmail_guard] " + reason,
        }
    }, ensure_ascii=False))
    sys.exit(0)


def main():
    data = json.load(sys.stdin)
    event = data.get("hook_event_name", "PreToolUse")
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}

    if event == "PostToolUse":
        if tool in ("mcp__Gmail__create_draft",):
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": (
                    "[gmail_guard] Before telling the user the draft is ready, or scheduling/sending it: "
                    "call mcp__Gmail__get_draft with messageFormat FULL_CONTENT and confirm (1) no visible text "
                    "contains google.com/url, (2) the signature is the gmail_signature block with real links."
                ),
            }}, ensure_ascii=False))
        sys.exit(0)

    if tool == "mcp__Gmail__send_message" and ti.get("draftId"):
        sys.exit(0)  # sending an existing draft; its content was checked when created

    plain = ti.get("body") or ti.get("forwardText") or ""
    html = ti.get("htmlBody") or ""
    allText = plain + "\n" + html

    if tool == "mcp__Gmail__update_draft":
        if plain or html:
            deny("update_draft で本文を変えると署名が消え、URL も壊れます。htmlBody と includeSignature: true で新しい下書きを作り、古い下書きを削除してください。")
        sys.exit(0)

    if tool not in CREATE_TOOLS:
        sys.exit(0)

    if "google.com/url" in allText:
        deny("本文に google.com/url の転送URLが含まれています。元のURLに直してください。")
    if plain and not html:
        deny("書式なしの body/forwardText だけで送ると URL が google.com/url に書き換わります。htmlBody を使ってください。")
    for m in SIGNATURE_MARKERS:
        if m in allText:
            deny("署名を本文に手で書かないでください（URL が壊れます）。署名部分を消し、includeSignature: true を付けてください。")
    if not ti.get("includeSignature"):
        deny("includeSignature: true がありません。Gmail に登録した署名を使ってください。")
    sys.exit(0)


if __name__ == "__main__":
    main()
