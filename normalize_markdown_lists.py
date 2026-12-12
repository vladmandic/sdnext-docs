"""Normalize Markdown lists for Python-Markdown."""

import re


LIST_ITEM = re.compile(r"^( *)([-+*]|\d+[.)])([ \t]+)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
QUOTE = re.compile(r"^( {0,3}(?:> ?)+)(.*)$")
ADMONITION_MARKER = re.compile(r"^\[![A-Z]+\]$", re.IGNORECASE)


def normalize_markdown(text: str) -> str:
    lines = text.splitlines(keepends=True)
    output = []
    stack: list[tuple[int, int]] = []
    fence_char = None
    fence_length = 0
    in_front_matter = bool(lines and lines[0].strip() == "---")

    for index, line in enumerate(lines):
        content = line.rstrip("\r\n")
        ending = line[len(content):]

        if in_front_matter:
            output.append(line)
            if index > 0 and content.strip() in {"---", "..."}:
                in_front_matter = False
            continue

        fence = FENCE.match(content)
        if fence:
            marker, remainder = fence.groups()
            if fence_char is None:
                fence_char = marker[0]
                fence_length = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_length and not remainder.strip():
                fence_char = None
            output.append(line)
            continue
        if fence_char is not None:
            output.append(line)
            continue

        quote = QUOTE.match(content)
        if quote:
            prefix, quoted_content = quote.groups()
            if not quoted_content.strip():
                output.append(prefix.rstrip() + ending)
                continue
            if LIST_ITEM.match(quoted_content):
                previous = output[-1].rstrip("\r\n") if output else ""
                previous_quote = QUOTE.match(previous)
                previous_content = previous_quote.group(2) if previous_quote else ""
                if (
                    previous_content.strip()
                    and not LIST_ITEM.match(previous_content)
                    and not ADMONITION_MARKER.fullmatch(previous_content.strip())
                ):
                    output.append(prefix.rstrip() + (ending or "\n"))
            output.append(line)
            continue

        item = LIST_ITEM.match(content)
        if item:
            indent, marker, spacing = item.groups()
            source_indent = len(indent)
            had_list_context = bool(stack)

            while stack and source_indent < stack[-1][0]:
                stack.pop()

            if stack:
                parent_content_indent, parent_output_indent = stack[-1]
                # Four extra columns past the item's content indicate an indented code block.
                if source_indent - parent_content_indent >= 4:
                    output.append(line)
                    continue
                output_indent = parent_output_indent + 4
            else:
                if source_indent >= 4:
                    output.append(line)
                    continue
                output_indent = source_indent
                previous = output[-1].rstrip("\r\n") if output else ""
                if (
                    not had_list_context
                    and previous.strip()
                    and not LIST_ITEM.match(previous)
                ):
                    output.append(ending or "\n")

            content_indent = source_indent + len(marker) + len(spacing)
            stack.append((content_indent, output_indent))
            output.append(
                " " * output_indent + marker + spacing + content[item.end():] + ending
            )
            continue

        if content.strip() and not content.lstrip().startswith(">"):
            source_indent = len(content) - len(content.lstrip(" "))
            while stack and source_indent < stack[-1][0]:
                stack.pop()
        output.append(line)

    return "".join(output)


def prepare_notes_markdown(markdown: str) -> str:
    intro, separator, remainder = markdown.partition("## Quick links")
    if not separator:
        return markdown

    lines = intro.splitlines()
    opening = next((i for i, line in enumerate(lines) if line.strip() == '<div align="center">'), None)
    logo = next((i for i, line in enumerate(lines) if line.lstrip().startswith("<img ")), None)
    closing = next(
        (i for i, line in enumerate(lines) if logo is not None and i > logo and line.strip() == "</div>"),
        None,
    )
    if opening is None or logo is None or closing is None or not opening < logo < closing:
        return markdown

    output = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if (
            "img.shields.io/" in line
            or index == closing
            or (index > closing and stripped == "<br>")
        ):
            continue
        if index == logo:
            output.extend((line, "</div>"))
        elif stripped == "# SD.Next":
            output.append("## SD.Next")
        else:
            output.append(line)

    return "\n".join(output).rstrip() + "\n\n" + separator + remainder


def on_page_markdown(markdown: str, page, **kwargs) -> str:
    if page.file.src_path == "Notes.md":
        markdown = prepare_notes_markdown(markdown)
    return normalize_markdown(markdown)
