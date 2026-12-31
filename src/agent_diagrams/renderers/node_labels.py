"""Size Graphviz nodes from the icon and the complete, escaped label."""

from __future__ import annotations

import html
import textwrap
from pathlib import Path


DEFAULT_LABEL_WIDTH = 20


def wrap_graphviz_label(label: str, *, width: int = DEFAULT_LABEL_WIDTH) -> str:
    """Wrap display text without changing the source or dropping explicit lines."""
    if width < 1:
        raise ValueError("Graphviz label width must be at least 1.")
    wrapper = textwrap.TextWrapper(
        width=width, break_on_hyphens=False, replace_whitespace=True
    )
    return "\n".join(
        part for line in label.split("\n") for part in (wrapper.wrap(line) or [""])
    )


def _lines(value: str, width: int, align: str) -> str:
    wrapped = wrap_graphviz_label(value, width=width)
    # Graphviz also expands backslash escapes like \N inside HTML labels.
    escaped = html.escape(wrapped).replace("\\", "&#92;")
    return escaped.replace("\n", f'<BR ALIGN="{align}"/>')


def detailed_label(
    title: str,
    description: str,
    icon: Path | None,
    *,
    layout: str,
    size: int,
    width: int,
) -> str:
    """Only the image cell is fixed. Graphviz measures the text and routes around it."""
    align = "LEFT" if layout == "left" else "CENTER"
    text = f'<B>{_lines(title, width, align)}</B>'
    if description:
        text += f'<BR ALIGN="{align}"/>{_lines(description, width, align)}'
    cells = f'<TD ALIGN="{align}" BALIGN="{align}">{text}</TD>'
    if icon:
        image = (
            f'<TD FIXEDSIZE="TRUE" WIDTH="{size}" HEIGHT="{size}">'
            f'<IMG SCALE="TRUE" SRC="{html.escape(str(icon))}"/></TD>'
        )
        gap = '<TD WIDTH="6"></TD>' if layout == "left" else '</TR><TR><TD HEIGHT="4"></TD></TR><TR>'
        cells = image + gap + cells
    return (
        '<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="0">'
        f'<TR>{cells}</TR></TABLE>>'
    )
