from collections.abc import Sequence
from typing import Any, cast

import pandas as pd
from rich.console import Console
from rich.table import Table


def table(
    data: Sequence[dict[str, Any] | str | tuple[Any, ...]],
    columns: Sequence[str],
    title: str | None = None,
    pager: bool = False,
):
    tbl = Table(title=title)

    for c in columns:
        tbl.add_column(c.title())

    if isinstance(data[0], str):
        for text in cast('Sequence[str]', data):
            tbl.add_row(text)
    elif isinstance(data[0], tuple):
        for row in cast('Sequence[tuple[Any, ...]]', data):
            tbl.add_row(*[str(s) for s in row])
    else:
        for mapping in cast('Sequence[dict[str, Any]]', data):
            tbl.add_row(*[mapping[c] for c in columns])

    console = Console()
    if pager:
        with console.pager():
            console.print(tbl)
    else:
        console.print(tbl)


def dataframe(df: pd.DataFrame, title: str | None = None, pager: bool = False):
    tbl = Table(title=title)

    if 'date' in df.columns:
        df['date'] = df['date'].dt.strftime('%d-%m-%Y')

    for c in df.columns:
        tbl.add_column(c.title())

    for _, item in df.iterrows():
        tbl.add_row(*[str(s) for s in list(item)])

    console = Console()
    if pager:
        with console.pager():
            console.print(tbl)
    else:
        console.print(tbl)
