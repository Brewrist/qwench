"""Find publications or read the public HTML version of an arXiv paper."""

import argparse
import json
import re
import sys
import webbrowser
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "Qwench-Research/1.0"}), timeout=45) as reply:
        return reply.read()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["search", "read", "google"])
    p.add_argument("query")
    p.add_argument("--count", type=int, default=8)
    a = p.parse_args()
    if a.action == "google":
        url = "https://www.google.com/search?" + urlencode({"q": a.query})
        print(url)
        webbrowser.open_new_tab(url)
    elif a.action == "search":
        data = json.loads(
            fetch(
                "https://api.crossref.org/works?"
                + urlencode({"query.bibliographic": a.query, "rows": a.count})
            )
        )
        for item in data["message"]["items"]:
            print((item.get("title") or ["Untitled"])[0], item["URL"])
    else:
        from bs4 import BeautifulSoup

        ref = a.query.removeprefix("https://arxiv.org/abs/").removeprefix("https://arxiv.org/html/")
        if not re.fullmatch(r"[0-9]{4}\.[0-9]{4,5}(v[0-9]+)?", ref):
            p.error("Use a numeric arXiv ID, including a version suffix if desired.")
        url = "https://arxiv.org/html/" + ref
        doc = BeautifulSoup(fetch(url), "html.parser")
        body = doc.find("article") or doc.find("main")
        if body is None:
            raise ValueError("No full HTML article. Check the publisher or arXiv PDF.")
        for tag in body.select("script,style,nav"):
            tag.decompose()
        for node in body.select("math[alttext]"):
            node.replace_with(node["alttext"])
        out = Path(__file__).resolve().parent / "local" / "papers" / (ref + ".txt")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(url + "\n\n" + body.get_text(" ", strip=True), encoding="utf8")
        print("Saved", out, "bytes", out.stat().st_size)


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main()
