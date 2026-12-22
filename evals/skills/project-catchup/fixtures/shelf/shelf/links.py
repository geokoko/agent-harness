"""Links and the tag each is filed under."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Link:
    url: str
    tag: str


def add(saved, url, tag):
    """The saved links with this one added, once."""
    link = Link(url, tag)
    return saved if link in saved else [*saved, link]


def by_tag(saved, tag):
    return [link for link in saved if link.tag == tag]
